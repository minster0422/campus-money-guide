"""JAKKU FIT: explainable, deterministic card matching. KRW and points stay separate.
Only confirmed merchant transactions and calculable benefits are ranked. No live issuance check.
"""
from decimal import Decimal
from services.finance_match import annual_parking, budget, saving_interest, TAX

TYPES={'대중교통':'통학생형','카페':'카페형','편의점':'간편생활형','외식':'외식생활형','배달':'외식생활형','온라인 쇼핑':'쇼핑형','게임·앱':'취미생활형','OTT·구독':'취미생활형','기타':'일상소비형','뷰티':'쇼핑형','마트':'생활비 관리형','통신':'고정비 관리형','문화':'문화생활형','영화':'문화생활형','레저':'취미생활형','교육':'학습형'}

def profile(spending):
    if any(v<0 for v in spending.values()): raise ValueError('negative spending')
    total=sum(spending.values())
    top=sorted([(k,v,v/total if total else 0) for k,v in spending.items() if v],key=lambda x:-x[1])
    if not top: label='분석 대기'
    elif top[0][2]<.25 or (len(top)>1 and top[0][2]-top[1][2]<.05): label='균형소비형'
    else: label=TYPES.get(top[0][0],'일상소비형')
    return {'total':total,'top':top,'type':label}

def tier_cap(tiers,prev):
    return max((cap for threshold,cap in tiers if prev>=threshold),default=0)

def related_cards(cards,spending):
    """Discovery only: do not imply a benefit can be earned or a card issued."""
    top=[x[0] for x in profile(spending)['top'][:3]]
    out=[]
    for c in cards:
        rules=[r for r in c['rules'] if r['category'] in top]
        if rules: out.append((c,rules))
    return sorted(out,key=lambda x:(min(top.index(r['category']) for r in x[1]),-len({r['category'] for r in x[1]}),x[0]['name']))

def calculate_rule(r,prev,amount,count):
    if prev<r['prev'] or amount<r['minimum'] or count<=0: return 0
    n=min(count,r['count']) if r['count'] is not None else count
    if r.get('monthly_aggregate'):
        raw=int(Decimal(amount)*n*Decimal(str(r['rate']))/100)
    else:
        base=min(amount,r.get('max_transaction',amount))
        per=r['fixed'] if r['fixed'] is not None else int(Decimal(base)*Decimal(str(r['rate']))/100)
        raw=min(amount,per)*n
    cap=tier_cap(r['cap_tiers'],prev) if r.get('cap_tiers') else r['cap']
    if cap is not None: raw=min(raw,cap)
    if r.get('daily_cap') is not None: raw=min(raw,r['daily_cap'])
    return raw

def rank_cards(cards,spending,transactions,prev,weekend=30,general=False,confirmed=(),transit=0,kind='전체'):
    """transactions: category -> (merchant, amount, count), one confirmed merchant per category.
    transit is qualifying monthly postpaid bus/subway spend, bounded by category budget.
    For basic cards general explicitly opts into eligible non-transit spend; basic points stay separate.
    """
    if prev<0 or not 0<=weekend<=100 or transit<0 or any(v<0 for v in spending.values()): raise ValueError('invalid inputs')
    total=sum(spending.values()); transit=min(transit,spending.get('대중교통',0)); out=[]
    for c in cards:
        cid=c['id']; breakdown={}; points=None; excluded=[]; evaluated=False
        if c.get('requires_confirmation') and cid not in confirmed:
            excluded.append('가입·발급 및 거래 조건 미확인')
        elif cid in ('kakao','shinhan'):
            if general:
                for cat,amount in spending.items():
                    if cat=='대중교통' or amount<=0: continue
                    rate=Decimal('0.002')+(Decimal(str(weekend))/100*Decimal('0.002') if cid=='kakao' else 0)
                    breakdown[cat]=int(Decimal(amount)*rate)
                evaluated=True
                if cid=='shinhan': points=sum(breakdown.values());breakdown={}
                excluded.append('기본 혜택만 산정, 교통·추가 혜택 제외')
            else: excluded.append('기본 혜택 대상 결제 확인 필요')
        else:
            for r in c['rules']:
                cat=r['category']
                if cat=='간편결제' or spending.get(cat,0)<=0: continue
                if not (r['calc'] or r.get('fit_calc')) or r['prev'] is None or r['minimum'] is None:
                    excluded.append(cat+' 세부 조건 미확인');continue
                if kind!='전체' and r['kind']!=kind: continue
                if r.get('monthly_aggregate'):
                    amt,n=transit,1
                    if not amt: continue
                else:
                    if cat not in transactions: continue
                    merchant,amt,n=transactions[cat]
                    if amt<=0 or n<0: raise ValueError('invalid transaction')
                    if merchant not in [m.strip() for m in r['merchants'].split(',')]: continue
                    n=min(n,spending[cat]//amt)
                evaluated=True
                v=calculate_rule(r,prev,amt,n)
                # Same category's alternatives never stack on the same transaction.
                breakdown[cat]=max(breakdown.get(cat,0),v)
            if not evaluated and not excluded: excluded.append('대상 가맹점 또는 교통 결제 확인 필요')
        if cid=='kakao' and kind not in ('전체','캐시백'): evaluated=False;breakdown={}
        if cid=='shinhan' and kind not in ('전체','포인트'): evaluated=False;points=None
        gross=sum(breakdown.values()); cap=c.get('total_cap')
        if c.get('total_cap_tiers') and prev>=c['total_cap_tiers'][0][0]: cap=tier_cap(c['total_cap_tiers'],prev)
        cash=min(gross,cap) if cap is not None else gross
        if points is not None or not evaluated: cash=None
        out.append(dict(card=c,cash=cash,points=points,breakdown=breakdown,cap_adjustment=gross-cash if cash is not None else 0,notes=list(dict.fromkeys(excluded)),detail=[f'{k} {v:,}원' for k,v in breakdown.items()],effective=(cash/total*100 if total and cash is not None else None)))
    return sorted(out,key=lambda x:(x['cash'] is not None,x['cash'] or 0,x['points'] or 0),reverse=True)

def report(card_month,parking_year,saving_year):
    return [{'개월':m,'카드 누적 절약액':round(card_month*m),'파킹 누적 이자':round(parking_year*m/12),'적금 만기 이자':round(saving_year if m==12 else 0),'누적 경제적 혜택':round(card_month*m+parking_year*m/12+(saving_year if m==12 else 0))} for m in range(1,13)]
