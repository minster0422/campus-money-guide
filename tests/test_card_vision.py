import csv
import unittest
from pathlib import Path

import cv2
import numpy as np

from services.card_vision import CardMatcher

ROOT = Path(__file__).resolve().parents[1]
with open(ROOT / "data" / "card_scan_cards.csv", encoding="utf-8") as file:
    CARDS = {row["id"]: cv2.imread(str(ROOT / row["image_path"]), cv2.IMREAD_COLOR) for row in csv.DictReader(file)}


def fake_photo(card: np.ndarray, seed: int) -> np.ndarray:
    """Tilt the card, paste it on a noisy background and darken it slightly."""
    rng = np.random.default_rng(seed)
    background = np.clip(rng.normal(120, 30, (900, 1200, 3)), 0, 255)
    h, w = card.shape[:2]
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    target = np.float32([[380, 120], [800, 160], [820, 760], [360, 720]]) + rng.uniform(-20, 20, (4, 2)).astype(np.float32)
    matrix = cv2.getPerspectiveTransform(corners, target)
    warped = cv2.warpPerspective(card, matrix, (1200, 900))
    mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), matrix, (1200, 900))[..., None] / 255.0
    return ((warped * mask + background * (1 - mask)) * 0.8).astype(np.uint8)


class CardMatcherTest(unittest.TestCase):
    def build(self, skip=None):
        matcher = CardMatcher()
        for card_id, image in CARDS.items():
            if card_id != skip:
                matcher.add(card_id, image)
        return matcher

    def test_finds_each_registered_card(self):
        matcher = self.build()
        for seed, (card_id, image) in enumerate(CARDS.items()):
            self.assertEqual(matcher.identify(fake_photo(image, seed)).card_id, card_id)

    def test_unregistered_card_is_not_mistaken_for_another(self):
        for seed, (card_id, image) in enumerate(CARDS.items()):
            self.assertIsNone(self.build(skip=card_id).identify(fake_photo(image, seed)).card_id)

    def test_photo_without_card_returns_none(self):
        empty = np.clip(np.random.default_rng(0).normal(120, 30, (900, 1200, 3)), 0, 255).astype(np.uint8)
        self.assertIsNone(self.build().identify(empty).card_id)


if __name__ == "__main__":
    unittest.main()
