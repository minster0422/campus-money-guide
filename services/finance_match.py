"""Conservative, deterministic educational scenarios; no issuance or return guarantee."""
from decimal import Decimal
from services.check_cards import estimate

TAX=0.846

def annual_parking(product, balance):
    if balance < 0: raise ValueError('negative balance')
    if product['limit'] is not None and balance > product['limit']: return None
    low=0; result=Decimal('0')
    for high,rate in product['tiers']:
        upper=balance if high is None else min(balance,high)
        result+=Decimal(max(0,upper-low))*Decimal(str(rate))/100
        if high is None or balance<=high: break
        low=high
    return float(result)

def budget(income,spending,other,cash,reserve_months):
    expense=sum(spending.values())+other
    surplus=income-expense
    target=expense*reserve_months
    gap=max(0,target-cash)
    return dict(expense=expense,surplus=surplus,reserve=target,gap=gap,monthly_save=0 if gap or surplus<=0 else surplus,monthly_reserve=min(gap,max(0,surplus)))

def card_scenarios(cards,spending,eligible,prev,weekend=30,general=False):
    """Eligible maps categories to (confirmed single rule merchant, amount per purchase, count).
    No overlapping payment-method bonus or uncertain rules. General base only on opted-in
    eligible spend; per-transaction rounding for KB, aggregate approximation for base cards.
    """
    total=sum(spending.values()); out=[]
    for c in cards:
        cid=c['id']; cash=None; points=None; detail=[]
        if cid=='kakao' and general:
            cash=int(Decimal(total)* (Decimal('0.002')+Decimal(str(weekend))/100*Decimal('0.002')))
            detail=['기본 캐시백만 (평일/주말 비중 가정)']
        elif cid=='shinhan' and general:
            points=int(Decimal(total)*Decimal('0.002')); detail=['기본 포인트만, 현금 합산 제외']
        elif cid=='kb':
            cash=0
            for rule in c['rules']:
                cat=rule['category']
                if cat not in eligible or cat=='간편결제' or rule['kind']=='포인트': continue
                merchant,amt,n=eligible[cat]
                if merchant not in [m.strip() for m in rule['merchants'].split(',')]: continue
                n=min(n,spending.get(cat,0)//amt) if amt>0 else 0
                val=estimate(rule,prev,amt,n)
                if val is not None:
                    cash+=val; detail.append(f'{cat} {val:,}원')
            if prev>=200000:
                cap=50000 if prev>=800000 else 40000 if prev>=600000 else 30000 if prev>=400000 else 20000
                cash=min(cash,cap)
            # Without explicit matching categories there is no comparable KB estimate.
            if not detail: cash=None
        out.append(dict(card=c,cash=cash,points=points,detail=detail))
    return sorted(out,key=lambda x:(x['cash'] is not None,x['cash'] or 0),reverse=True)

def saving_interest(monthly,term,rate):
    if monthly<0 or term<1 or rate<0: raise ValueError('invalid input')
    return monthly*rate/100*term*(term+1)/24
