import unittest
from pathlib import Path
from services.check_cards import load_check_cards,search_cards,estimate
class CheckCardTests(unittest.TestCase):
    def setUp(self):self.cards=load_check_cards(Path(__file__).resolve().parents[1]/'data/check_cards.json')
    def test_brand(self):
        result=search_cards(self.cards,query='스타벅스',min_rate=10)
        self.assertEqual([x[0]['id'] for x in result],['kb'])
    def test_cap(self):
        b=self.cards[1]['rules'][0];self.assertEqual(estimate(b,0,10000,10),3000)
    def test_prev(self):
        b=next(b for b in self.cards[1]['rules'] if b['category']=='편의점');self.assertEqual(estimate(b,199999,10000,4),0);self.assertEqual(estimate(b,200000,10000,4),2000)
    def test_fixed(self):
        b=next(b for b in self.cards[1]['rules'] if b['category']=='영화');self.assertEqual(estimate(b,200000,9000,4),0);self.assertEqual(estimate(b,200000,10000,4),8000)
    def test_unknown(self):
        b=self.cards[-1]['rules'][0];self.assertIsNone(estimate(b,200000,10000,4))
    def test_point(self):
        self.assertEqual(estimate(self.cards[2]['rules'][0],0,10000,4),80)
    def test_filter(self):
        self.assertTrue(all(c['sector']=='저축은행(2금융권)' for c,b in search_cards(self.cards,sectors=['저축은행(2금융권)'])))
    def test_other_conditions(self):self.assertEqual(estimate(self.cards[1]['rules'][0],0,10000,4,conditions_met=False),0)
