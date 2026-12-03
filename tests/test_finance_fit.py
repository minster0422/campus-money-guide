import unittest
from pathlib import Path
from services.check_cards import load_check_cards
from services.finance_fit import profile, related_cards, rank_cards, report

DATA=Path(__file__).resolve().parents[1]/'data'
class FitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.cards=load_check_cards(DATA/'check_cards.json')
    def test_profile_transit(self):
        self.assertEqual(profile({'대중교통':150000,'카페':30000,'외식':50000})['type'],'통학생형')
    def test_profile_dining(self):
        self.assertEqual(profile({'대중교통':40000,'외식':250000,'카페':50000})['type'],'외식생활형')
    def test_profile_empty_tie(self):
        self.assertEqual(profile({})['type'],'분석 대기');self.assertEqual(profile({'카페':100,'외식':100})['type'],'균형소비형')
    def test_discovery_changes(self):
        a=related_cards(self.cards,{'대중교통':150000,'카페':20000})
        b=related_cards(self.cards,{'외식':250000,'카페':20000})
        self.assertIn(a[0][0]['id'],('hana-transit','kbank'))
        self.assertEqual(b[0][0]['id'],'ego')
    def test_transit_rank(self):
        r=rank_cards(self.cards,{'대중교통':150000,'기타':160000},{},300000,general=True,confirmed=['hana-transit'],transit=150000)
        self.assertEqual(r[0]['card']['id'],'hana-transit');self.assertEqual(r[0]['cash'],3000)
    def test_transit_tier_and_spend_cap(self):
        for prev,spend,expected in [(299999,100000,0),(600000,100000,6000),(600000,20000,2000)]:
            r=next(r for r in rank_cards(self.cards,{'대중교통':spend},{},prev,confirmed=['hana-transit'],transit=200000) if r['card']['id']=='hana-transit')
            self.assertEqual(r['cash'],expected)
    def test_dining_rank(self):
        r=rank_cards(self.cards,{'외식':250000,'기타':60000},{'외식':('맥도날드',10000,25)},0,general=True,confirmed=['ego'])
        self.assertEqual(r[0]['card']['id'],'ego');self.assertEqual(r[0]['cash'],2000)
    def test_issuer_confirmation(self):
        r=next(r for r in rank_cards(self.cards,{'외식':250000},{'외식':('맥도날드',10000,25)},0) if r['card']['id']=='ego')
        self.assertIsNone(r['cash'])
    def test_minimum_and_merchant(self):
        for merchant,amount,expected in [('맥도날드',9000,0),('맥도날드',10000,1000),('일반 식당',10000,None)]:
            r=next(r for r in rank_cards(self.cards,{'외식':19000},{'외식':(merchant,amount,10)},0,confirmed=['ego']) if r['card']['id']=='ego');self.assertEqual(r['cash'],expected)
    def test_total_cap(self):
        spending={'카페':100000,'게임·앱':100000,'문화':100000,'영화':100000,'레저':100000}
        tx={'카페':('스타벅스',10000,10),'게임·앱':('앱스토어',10000,10),'문화':('인터파크 공연 티켓',10000,10),'영화':('CGV',10000,10),'레저':('에버랜드',30000,3)}
        r=next(r for r in rank_cards(self.cards,spending,tx,200000) if r['card']['id']=='kb')
        self.assertEqual(r['cash'],20000);self.assertGreater(r['cap_adjustment'],0)
    def test_points_and_general(self):
        r={r['card']['id']:r for r in rank_cards(self.cards,{'카페':410000,'대중교통':100000},{},0,general=True)}
        self.assertEqual(r['kakao']['cash'],1066);self.assertEqual(r['shinhan']['points'],820);self.assertIsNone(r['shinhan']['cash'])
    def test_filter(self):
        r=rank_cards(self.cards,{'카페':40000},{'카페':('스타벅스',10000,4)},0,general=True,kind='포인트')
        self.assertTrue(all(x['cash'] is None for x in r))
    def test_report(self):
        r=report(3000,24000,10000);self.assertEqual(r[0]['누적 경제적 혜택'],5000);self.assertEqual(r[-1]['누적 경제적 혜택'],70000);self.assertEqual(r[10]['적금 만기 이자'],0)
if __name__=='__main__':unittest.main()
