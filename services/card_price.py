from __future__ import annotations

from dataclasses import dataclass

import requests

TCGDEX_API = "https://api.tcgdex.net/v2"


@dataclass(frozen=True)
class CardPrice:
    value: float
    currency: str
    basis: str
    as_of: str
    source: str
    live: bool


def parse_cardmarket(card: dict) -> CardPrice | None:
    """Read the Cardmarket average from a TCGdex card response."""
    market = (card.get("pricing") or {}).get("cardmarket") or {}
    value = market.get("avg") if market.get("avg") is not None else market.get("trend")
    if value is None:
        return None
    return CardPrice(
        value=float(value),
        currency=str(market.get("unit") or "EUR"),
        basis="Cardmarket 평균 거래가",
        as_of=str(market.get("updated") or "")[:10],
        source="TCGdex",
        live=True,
    )


def fetch_card_price(lang: str, card_id: str, *, session=None, timeout: int = 8) -> CardPrice | None:
    """Fetch today's price from the TCGdex API; return None when it is unavailable."""
    client = session or requests
    try:
        response = client.get(
            f"{TCGDEX_API}/{lang}/cards/{card_id}",
            timeout=timeout,
            headers={"User-Agent": "CampusMoneyGuide/1.0 (student project)"},
        )
        response.raise_for_status()
        return parse_cardmarket(response.json())
    except (requests.RequestException, ValueError):
        return None


def saved_price(card: dict) -> CardPrice:
    """Return the snapshot stored in data/card_scan_cards.csv."""
    return CardPrice(
        value=float(card["saved_value"]),
        currency=str(card["currency"]),
        basis=str(card["price_basis"]),
        as_of=str(card["as_of"]),
        source=str(card["source_name"]),
        live=False,
    )
