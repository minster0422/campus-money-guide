import unittest,json
from pathlib import Path
from services.finance_match import annual_parking,budget,card_scenarios,saving_interest
from services.check_cards import load_check_cards
DATA=Path(__file__).resolve().parents[1]/'data'
class FinanceMatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards=load_check_cards(DATA/'check_cards.json')
        cls.parking={p['id']:p for p in json.loads((DATA/'parking_accounts.json').read_text(encoding='utf-8'))}
    def test_parking_tiers(self):
        self.assertAlmostEqual(annual_parking(self.parking['ok-small'],1000000),29000)
        self.assertAlmostEqual(annual_parking(self.parking['ok-flex'],6000000),174500)
        self.assertAlmostEqual(annual_parking(self.parking['kbank-plus'],51000000),927000)
    def test_parking_limit(self):
        self.assertIsNone(annual_parking(self.parking['kakao-safe'],100000001))
        self.assertEqual(annual_parking(self.parking['kakao-safe'],0),0)
    def test_budget_reserve(self):
        r=budget(700000,{'카페':400000},100000,1000000,3)
        self.assertEqual(r['surplus'],200000)
        self.assertEqual(r['gap'],500000)
        self.assertEqual(r['monthly_save'],0)
        self.assertEqual(r['monthly_reserve'],200000)
    def test_budget_surplus(self):
        self.assertEqual(budget(700000,{'카페':400000},100000,1500000,3)['monthly_save'],200000)
        self.assertEqual(budget(300000,{'카페':400000},0,2000000,3)['monthly_save'],0)
    def test_cash_points_separate(self):
        result={r['card']['id']:r for r in card_scenarios(self.cards,{'카페':410000},{},0,30,True)}
        self.assertEqual(result['kakao']['cash'],1066)
        self.assertEqual(result['shinhan']['points'],820)
        self.assertIsNone(result['shinhan']['cash'])
        self.assertIsNone(result['ego']['cash'])
    def test_merchant_and_limits(self):
        result={r['card']['id']:r for r in card_scenarios(self.cards,{'카페':40000,'편의점':30000},{'카페':('스타벅스',5000,20),'편의점':('CU',5000,6)},0)}
        self.assertEqual(result['kb']['cash'],3000)
        self.assertIsNone(result['kakao']['cash'])
    def test_not_matching(self):
        r=next(r for r in card_scenarios(self.cards,{'카페':40000},{'카페':('메가커피',5000,8)},0) if r['card']['id']=='kb')
        self.assertIsNone(r['cash'])
    def test_saving(self):
        self.assertAlmostEqual(saving_interest(100000,12,4),26000)
if __name__=='__main__': unittest.main()
