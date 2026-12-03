"""Run from project root: python -m scripts.demo_finance_fit"""
from pathlib import Path
from services.check_cards import load_check_cards
from services.finance_fit import profile, rank_cards, report
cards=load_check_cards(Path(__file__).resolve().parents[1]/'data/check_cards.json')
scenarios=[('통학',{'대중교통':150000,'카페':30000,'외식':80000,'기타':60000},{},300000,['hana-transit'],150000),('외식',{'외식':250000,'카페':40000,'기타':50000},{'외식':('맥도날드',10000,25)},0,['ego'],0),('카페',{'카페':150000,'외식':80000,'기타':50000},{'카페':('스타벅스',5000,30)},0,[],0)]
for name,sp,tx,prev,confirmed,transit in scenarios:
    ranked=rank_cards(cards,sp,tx,prev,general=True,confirmed=confirmed,transit=transit)
    print(f"\n{name} 예시 / {profile(sp)['type']} (조건 충족 가정)")
    for r in ranked:
        if r['cash'] is not None: print(f"{r['card']['name']}: 월 {r['cash']:,}원 / 연 {r['cash']*12:,}원")
