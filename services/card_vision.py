from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

MAX_SIDE = 800
# Artwork window of a standard Pokémon card as (left, top, right, bottom) fractions.
# The name bar, attack text and footer repeat across cards of one set, so only the
# picture is used to tell cards apart.
POKEMON_ART_BOX = (0.06, 0.09, 0.94, 0.56)


def to_gray(image: np.ndarray) -> np.ndarray:
    """Return a contrast-normalized grayscale image no larger than MAX_SIDE."""
    if image.ndim == 3 and image.shape[2] == 4:
        alpha = image[:, :, 3:4].astype(np.float32) / 255.0
        rgb = image[:, :, :3].astype(np.float32)
        image = (rgb * alpha + 255.0 * (1.0 - alpha)).astype(np.uint8)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    scale = MAX_SIDE / max(gray.shape[:2])
    if scale < 1.0:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)


@dataclass
class CardMatch:
    card_id: str | None
    inliers: int
    runner_up: int
    scores: dict[str, int] = field(default_factory=dict)


@dataclass
class _Reference:
    keypoints: tuple
    descriptors: np.ndarray
    corners: np.ndarray


class CardMatcher:
    """Identify which registered card appears in a photo.

    Each registered card image is reduced to SIFT keypoints. Keypoints that also
    appear on another registered card (a shared frame, logo or text box) are
    dropped, so only artwork unique to each card is compared. A query photo is
    matched against every card, and a RANSAC homography keeps only matches that
    agree on one consistent card position. The card with the most consistent
    matches wins, unless it is too weak or too close to the runner-up, in which
    case no card is returned.
    """

    def __init__(self, min_inliers: int = 15, min_margin: float = 2.0, ratio: float = 0.75,
                 art_box: tuple[float, float, float, float] | None = POKEMON_ART_BOX):
        self.art_box = art_box
        self.min_inliers = min_inliers
        self.min_margin = min_margin
        self.ratio = ratio
        self._sift = cv2.SIFT_create(nfeatures=2000)
        self._matcher = cv2.BFMatcher(cv2.NORM_L2)
        self._cards: dict[str, _Reference] = {}
        self._ready = False

    def add(self, card_id: str, image: np.ndarray) -> None:
        gray = to_gray(image)
        h, w = gray.shape
        mask = None
        if self.art_box is not None:
            left, top, right, bottom = self.art_box
            mask = np.zeros_like(gray)
            mask[int(top * h):int(bottom * h), int(left * w):int(right * w)] = 255
        keypoints, descriptors = self._sift.detectAndCompute(gray, mask)
        if descriptors is None or len(keypoints) < 10:
            raise ValueError(f"{card_id}: not enough visual detail to register")
        corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
        self._cards[card_id] = _Reference(keypoints, descriptors, corners)
        self._ready = False

    def _drop_shared(self) -> None:
        shared = {card_id: set() for card_id in self._cards}
        for a, ref_a in self._cards.items():
            for b, ref_b in self._cards.items():
                if a >= b:
                    continue
                pairs = self._matcher.knnMatch(ref_a.descriptors, ref_b.descriptors, k=2)
                good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.8 * p[1].distance]
                if len(good) < 8:
                    continue
                src = np.float32([ref_a.keypoints[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
                dst = np.float32([ref_b.keypoints[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
                _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
                if mask is None:
                    continue
                for m, keep in zip(good, mask.ravel()):
                    if keep:
                        shared[a].add(m.queryIdx)
                        shared[b].add(m.trainIdx)
        for card_id, ref in self._cards.items():
            keep = [i for i in range(len(ref.keypoints)) if i not in shared[card_id]]
            if len(keep) >= 10:
                ref.keypoints = tuple(ref.keypoints[i] for i in keep)
                ref.descriptors = ref.descriptors[keep]
        self._ready = True

    def identify(self, image: np.ndarray) -> CardMatch:
        if not self._ready:
            self._drop_shared()
        gray = to_gray(image)
        keypoints, descriptors = self._sift.detectAndCompute(gray, None)
        scores = {card_id: self._inliers(ref, keypoints, descriptors) for card_id, ref in self._cards.items()}
        ranked = sorted(scores.values(), reverse=True) + [0, 0]
        best_id = max(scores, key=scores.get) if scores else None
        best, runner_up = ranked[0], ranked[1]
        accepted = best >= self.min_inliers and best >= self.min_margin * max(runner_up, 1)
        return CardMatch(best_id if accepted else None, best, runner_up, scores)

    def _inliers(self, ref: _Reference, keypoints: tuple, descriptors: np.ndarray | None) -> int:
        if descriptors is None or len(keypoints) < 4:
            return 0
        pairs = self._matcher.knnMatch(ref.descriptors, descriptors, k=2)
        good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < self.ratio * p[1].distance]
        if len(good) < 4:
            return 0
        src = np.float32([ref.keypoints[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
        dst = np.float32([keypoints[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
        homography, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
        if homography is None or not _plausible(cv2.perspectiveTransform(ref.corners, homography)):
            return 0
        return int(mask.sum())


def _plausible(quad: np.ndarray) -> bool:
    """Reject homographies that fold the card or shrink it to almost nothing."""
    points = quad.reshape(-1, 2)
    return bool(cv2.isContourConvex(points.astype(np.float32)) and cv2.contourArea(points) > 400)
