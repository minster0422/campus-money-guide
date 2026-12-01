import unittest

import requests

from services.card_price import fetch_card_price, parse_cardmarket, saved_price

SAMPLE = {
    "id": "M2a-240",
    "name": "メガゲンガーex",
    "pricing": {"cardmarket": {"updated": "2026-11-28T03:12:35.315Z", "unit": "EUR", "avg": 266.4, "trend": 264.02}, "tcgplayer": None},
}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payload=None, error=None):
        self.payload, self.error, self.urls = payload, error, []

    def get(self, url, **kwargs):
        self.urls.append(url)
        if self.error:
            raise self.error
        return FakeResponse(self.payload)


class CardPriceTest(unittest.TestCase):
    def test_reads_cardmarket_average(self):
        price = parse_cardmarket(SAMPLE)
        self.assertEqual((price.value, price.currency, price.as_of, price.live), (266.4, "EUR", "2026-11-28", True))

    def test_missing_pricing_returns_none(self):
        self.assertIsNone(parse_cardmarket({"id": "x", "pricing": {"cardmarket": None}}))

    def test_fetch_uses_language_and_card_id(self):
        session = FakeSession(SAMPLE)
        self.assertEqual(fetch_card_price("ja", "M2a-240", session=session).value, 266.4)
        self.assertEqual(session.urls, ["https://api.tcgdex.net/v2/ja/cards/M2a-240"])

    def test_network_failure_returns_none_so_saved_price_is_used(self):
        self.assertIsNone(fetch_card_price("ja", "M2a-240", session=FakeSession(error=requests.ConnectionError())))
        saved = saved_price({"saved_value": "266.40", "currency": "EUR", "price_basis": "Cardmarket 평균 거래가", "as_of": "2026-11-28", "source_name": "TCGdex"})
        self.assertEqual((saved.value, saved.live), (266.4, False))


if __name__ == "__main__":
    unittest.main()
