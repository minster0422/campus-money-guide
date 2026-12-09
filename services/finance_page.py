from pathlib import Path
import json
import pandas as pd
import streamlit as st
from services.check_cards import load_check_cards
from services.check_card_page import render_check_cards
from services.finance_fit import annual_parking,budget,rank_cards,related_cards,profile,report,saving_interest,TAX
from services.time_pay import MIN_WAGE_2026,format_days,format_work_time,share_of_income,work_time_for_price
import altair as alt

CATS={'대중교통':6,'카페':4,'편의점':3,'외식':6,'배달':6,'온라인 쇼핑':5,'기타':10,'뷰티':0,'OTT·구독':0,'통신':0,'게임·앱':0,'문화':0,'영화':0,'레저':0,'마트':0,'교육':0}

def won(v): return f'{round(v):,}원'

def render_finance(data_dir:Path):
    cards=load_check_cards(data_dir/'check_cards.json')
    parking=json.loads((data_dir/'parking_accounts.json').read_text(encoding='utf-8'))
    savings=pd.read_csv(data_dir/'savings.csv')
    st.markdown('<div class="eyebrow">자꾸아껴 · JAKKU FIT</div>',unsafe_allow_html=True)
    st.title('내 생활에 딱 맞는 금융생활')
    st.caption('한 번 입력하고, 체크카드와 통장·적금을 함께 비교해 보세요. 신용카드·대출 제외.')
    st.subheader('01. 나의 한 달')
    # Callbacks run before the next render, so existing slider state updates safely.
    def apply_example(example):
        for cat in CATS: st.session_state['fin_sp_'+cat]=example.get(cat,0)
        st.session_state['fin_general']=False
    ex1,ex2,ex3=st.columns(3)
    ex1.button('통학생 소비 예시',on_click=apply_example,args=({'대중교통':15,'카페':3,'편의점':3,'외식':8,'기타':5},),width='stretch')
    ex2.button('외식생활 소비 예시',on_click=apply_example,args=({'대중교통':4,'카페':5,'편의점':3,'외식':25,'배달':5,'기타':5},),width='stretch')
    ex3.button('카페 소비 예시',on_click=apply_example,args=({'대중교통':4,'카페':15,'편의점':3,'외식':8,'기타':5},),width='stretch')
    st.caption('예시는 소비액만 채웁니다. 실제 거래·발급 조건을 확인해야 금액 순위에 반영됩니다.')
    with st.container(border=True):
        a,b,c=st.columns(3)
        income=a.number_input('월 평균 수입 (만원)',0,10000,70,key='fin_income')*10000
        cash=b.number_input('현재 보유 여유현금 (만원)',0,10000,100,key='fin_cash')*10000
        other=c.number_input('카드 외 생활비 (만원)',0,10000,10,key='fin_other')*10000
        st.caption('아래 항목은 월 카드 소비액입니다. 카드 외 생활비에는 월세·현금 지출 등 중복되지 않는 금액을 입력하세요.')
        spending={}
        cols=st.columns(2)
        for i,(cat,default) in enumerate(list(CATS.items())[:7]):
            spending[cat]=cols[i%2].slider(cat+' (만원)',0,100,default,key='fin_sp_'+cat)*10000
        with st.expander('세부 소비 항목 추가 (기타와 중복 입력하지 않기)'):
            cols=st.columns(2)
            for i,(cat,default) in enumerate(list(CATS.items())[7:]):
                spending[cat]=cols[i%2].slider(cat+' (만원)',0,100,default,key='fin_sp_'+cat)*10000
        a,b,c=st.columns(3)
        prev=a.number_input('전월 인정 실적 (만원)',0,1000,20,key='fin_prev')*10000
        reserve=b.selectbox('비상금 목표 (개월 생활비)',[1,2,3,6],index=2,key='fin_reserve')
        weekend=c.slider('주말·공휴일 소비 비중 (%)',0,100,30,key='fin_weekend')
        general=st.checkbox('교통비 외 소비가 기본 캐시백·적립 대상이라고 가정 (제외 거래 없음)',value=False,key='fin_general')
        eligible={}
        with st.expander('자주 가는 가맹점·결제 횟수 입력 (특화 혜택 계산)',expanded=True):
            st.caption('업종별 실제 이용하는 가맹점 하나를 선택하고, 해당 결제만 입력하세요. 모든 카드에 동일 거래를 적용합니다. 지정 결제방식, 제외 점포 및 자동납부 조건도 확인한 경우만 선택하세요.')
            for cat in spending:
                if not spending[cat] or cat in ('대중교통','기타'): continue
                merchants=sorted({m.strip() for card in cards for r in card['rules'] if r['category']==cat and (r['calc'] or r.get('fit_calc')) for m in r['merchants'].split(',')})
                if not merchants: continue
                a,b,c=st.columns([2,1,1]);options=['선택 안 함']+merchants
                merchant=a.selectbox(cat+' 가맹점',options,key='fit_m_'+cat)
                if merchant!='선택 안 함':
                    amt=b.number_input('1회 결제 (원)',min_value=1,max_value=1000000,value=10000,step=1000,key='fit_amt_'+cat)
                    n=c.number_input('월 횟수',0,500,4,key='fit_n_'+cat)
                    if amt*n>spending[cat]: st.warning(f'{cat}: 입력한 업종 예산 범위까지만 반영합니다.')
                    eligible[cat]=(merchant,amt,n)
            transit=st.number_input('교통비 중 대상 후불 시내버스·지하철 월 결제액 (원)',min_value=0,max_value=max(1,spending.get('대중교통',0)),value=0,step=1000,key=f"fit_transit_{spending.get('대중교통',0)}")
            transit=min(transit,spending.get('대중교통',0))
            st.caption('고속·시외버스, 충전 및 정부 교통 환급은 계산하지 않습니다.')
        confirmed=[]
        with st.expander('발급·가입 조건 확인 및 혜택 유형'):
            for card in cards:
                if card.get('requires_confirmation'):
                    st.caption(card['eligibility']); st.markdown(f"[공식 조건 확인]({card['url']})")
                    if st.checkbox(card['name']+' 발급 및 거래 조건 충족 가정',key='fit_confirm_'+card['id']):confirmed.append(card['id'])
            benefit_kind=st.radio('원하는 혜택',['전체','할인','캐시백','포인트'],horizontal=True,key='fit_kind')
        pref=st.radio('추천 우선 금융권 (통장·적금)', ['전체','1금융권','2금융권'],horizontal=True,key='fin_pref')
        allow_ok=st.checkbox('OK저축은행 보통예금 미보유 조건 충족 (개인, 1인 1계좌 가정)',value=False,key='fin_ok')
    plan=budget(income,spending,other,cash,reserve)
    st.subheader('02. 소비 패턴 분석')
    a,b,c=st.columns(3)
    a.metric('월 카드 소비',won(sum(spending.values())))
    b.metric('월 전체 지출',won(plan['expense']))
    c.metric('월 남는 돈',won(plan['surplus']))
    data=pd.DataFrame({'업종':list(spending),'소비액':list(spending.values())}).query('소비액 > 0').sort_values('소비액',ascending=False)
    pf=profile(spending)
    if not data.empty:
        data['비중']=data['소비액']/pf['total']
        a,b=st.columns([1,1])
        a.altair_chart(alt.Chart(data).mark_arc(innerRadius=55).encode(theta='소비액:Q',color='업종:N',tooltip=['업종',alt.Tooltip('소비액:Q',format=','),alt.Tooltip('비중:Q',format='.1%')]),width='stretch')
        b.metric('나의 소비 유형',pf['type']);b.dataframe(data.assign(비중=data['비중'].map(lambda x:f'{x:.1%}')),hide_index=True,width='stretch')
        st.caption('우선 탐색할 혜택: '+ ' · '.join(f'{k} {share:.1%}' for k,_,share in pf['top'][:3]))
        with st.expander('내 소비 상위 업종에 해당하는 카드 먼저 보기',expanded=True):
            for card,rules in related_cards(cards,spending):
                with st.container(border=True):
                    st.markdown('**'+card['name']+'**');st.caption(card['eligibility'])
                    for r in rules:
                        benefit=f"{r['rate']:g}%" if r['rate'] is not None else f"건당 {r['fixed']:,}원" if r['fixed'] is not None else '별도 환급 조건'
                        st.write(f"{r['category']} · {r['merchants']} · {benefit} {r['kind']}")
                    st.link_button('공식 상품 확인',card['url'])
            st.caption('소비 상위 3개 업종의 관련 상품 탐색 결과입니다. 가입 및 혜택 가능 여부는 별도 확인하며, 계산 순위와는 다릅니다.')
    else: st.info('소비 금액을 입력하면 소비 유형이 표시됩니다.')
    a,b,c=st.columns(3)
    a.metric('비상금 목표',won(plan['reserve']))
    b.metric('비상금 부족액',won(plan['gap']))
    c.metric('월 적금 가능액 (보수적)',won(plan['monthly_save']))
    if plan['surplus']<0: st.warning('현재 소득보다 지출이 큽니다. 적금 가입보다 생활비 부족 해소가 우선입니다. 파킹통장 이자는 현금을 인출하지 않는 별도 가정입니다.')
    elif plan['gap']: st.info(f"비상금이 부족해 우선 월 {won(plan['monthly_reserve'])}까지 비상금에 배정하는 방식입니다. 적금은 비상금 확보 이후 비교하세요.")
    else: st.success('설정한 비상금 목표를 충족했습니다. 남는 월 소득 범위에서 적금을 비교할 수 있습니다.')
    st.subheader('03. 사기 전에 알바 시간으로 보기 · TIME PAY')
    st.caption('사고 싶은 물건값을 내 시급으로 나눠, 몇 시간 일해야 살 수 있는지 보여 줍니다.')
    with st.container(border=True):
        a,b=st.columns(2)
        item_price=a.number_input('사고 싶은 물건 가격 (원)',0,100_000_000,159_000,step=1_000,key='tp_price')
        wage=b.number_input('내 시급 (원)',0,1_000_000,MIN_WAGE_2026,step=10,key='tp_wage')
        work=work_time_for_price(item_price,wage)
        if work is None: st.info('물건 가격과 시급을 입력하면 일해야 하는 시간으로 바꿔 보여 줍니다.')
        else:
            a,b,c,d=st.columns(4)
            a.metric('일해야 하는 시간',format_work_time(work))
            b.metric('하루 5시간씩 일하면',format_days(work.days_at_5h))
            c.metric('하루 8시간씩 일하면',format_days(work.days_at_8h))
            share=share_of_income(item_price,income)
            d.metric('한 달 수입 중',f'{share:.0f}%' if share is not None else '수입 입력 필요')
        st.caption(f'기본 시급은 2026년 최저임금 {MIN_WAGE_2026:,}원입니다. 세금·주휴수당은 빼고 단순하게 계산합니다. 한 달 수입은 01에서 입력한 월 평균 수입입니다.')
    st.subheader('04. 나에게 맞는 상품 먼저 보기')
    results=rank_cards(cards,spending,eligible,prev,weekend,general,confirmed,transit,benefit_kind)
    ranked=[r for r in results if r['cash'] is not None and r['cash']>0]
    p_results=[]
    for p in parking:
        if pref!='전체' and p['sector']!=pref: continue
        if p['provider']=='OK저축은행' and not allow_ok: continue
        gross=annual_parking(p,cash)
        if gross is not None and cash>0: p_results.append((p,gross*TAX))
    p_results.sort(key=lambda x:x[1],reverse=True)
    # 12-month rates only; select a contribution within the disposable budget and product cap.
    monthly=st.number_input('비교할 월 적금액 (만원)',0,max(1,plan['monthly_save']//10000),value=min(10,plan['monthly_save']//10000),key=f"fin_save_{plan['monthly_save']//10000}")*10000
    monthly=min(monthly,plan['monthly_save'])
    s_results=[]
    for _,s in savings.iterrows():
        if pref=='2금융권' or monthly<=0 or s['rate_term_months']!=12 or not s['min_monthly']<=monthly<=s['max_monthly']: continue
        s_results.append((s,saving_interest(monthly,12,s['base_rate'])*TAX))
    s_results.sort(key=lambda x:x[1],reverse=True)
    a,b,c=st.columns(3)
    with a:
        with st.container(border=True):
            st.markdown('**체크카드 · 현금 혜택**')
            if ranked:
                r=ranked[0]; st.markdown('### '+r['card']['name']);st.metric('월 예상',won(r['cash']));st.caption('연 '+won(r['cash']*12));st.caption(' / '.join(r['detail']));st.link_button('공식 카드 보기',r['card']['url'])
            else: st.info('가맹점 선택 또는 기본 혜택 가정을 확인하면 비교할 수 있습니다.')
    with b:
        with st.container(border=True):
            st.markdown('**파킹통장 · 세후 이자**')
            if p_results:
                p,v=p_results[0];st.markdown('### '+p['name']);st.caption(p['provider']+' · '+p['sector']);st.metric('월평균 예상',won(v/12));st.caption('연 '+won(v));st.link_button('공식 통장 보기',p['url'])
            else: st.info('예치금과 가입조건을 확인해 주세요.')
    with c:
        with st.container(border=True):
            st.markdown('**적금 · 12개월 세후 이자**')
            if s_results:
                s,v=s_results[0];st.markdown('### '+s['name']);st.metric('만기 이자',won(v));st.caption('만기 수령액 '+won(monthly*12+v));st.link_button('공식 상품 보기',s['source_url'])
            else: st.info('비상금 확보 및 월 납입액 확인 후 비교. 저축은행 적금은 데이터 추가 필요.')
    st.caption('등록 상품 중 확인한 일부 혜택 기준 순위입니다. 전월 인정 실적은 각 후보 카드에서 동일하게 충족한다는 가정입니다. 가입·발급 보장 없음. 포인트는 원화와 분리하며 미확인 조건은 순위에서 제외합니다.')
    if ranked:
        st.markdown('**체크카드 TOP 3 — 예상 현금 혜택 순**')
        for i,r in enumerate(ranked[:3],1):
            with st.container(border=True):
                st.markdown(f"**{i}. {r['card']['name']}** · {r['card']['sector']}")
                a,b,c=st.columns(3);a.metric('월 예상 절약',won(r['cash']));b.metric('연 환산',won(r['cash']*12));c.metric('실질 혜택률',f"{r['effective']:.2f}%")
                st.caption('업종별 합산 근거: '+' / '.join(r['detail']))
                if r['cap_adjustment']:st.caption('통합한도 초과 차감 '+won(r['cap_adjustment']))
                st.caption(' · '.join(r['notes']));st.link_button('공식 카드 보기',r['card']['url'])
        st.bar_chart(pd.DataFrame({'카드':[r['card']['name'] for r in ranked],'월 예상 절약액':[r['cash'] for r in ranked]}).set_index('카드'),color='#73a957')
    with st.expander('카드별 산정 여부와 제한 조건'):
        for r in results:
            st.write(f"{r['card']['name']} · "+(won(r['cash']) if r['cash'] is not None else '현금 혜택 산정 제외')+' · '+' / '.join(r['notes']))
    with st.expander('다른 파킹통장·적금 비교'):
        for p,v in p_results: st.write(f"{p['provider']} {p['name']} · {p['sector']} · 월 {won(v/12)} / 연 {won(v)}")
        for s,v in s_results: st.write(f"{s['provider']} {s['name']} · 기본 연 {s['base_rate']:g}% · 12개월 세후 {won(v)}")
    for r in results:
        if r['points'] is not None: st.caption(f"{r['card']['name']}: 월 {r['points']:,}P / 연 {r['points']*12:,}P (현금 비교 제외)")
    st.subheader('05. 12개월 예상 혜택 리포트')
    cv=ranked[0]['cash'] if ranked else 0; pv=p_results[0][1] if p_results else 0; sv=s_results[0][1] if s_results else 0
    # Parking uses only starting cash; savings use future income, no double-counting.
    hist=pd.DataFrame(report(cv,pv,sv)).set_index('개월')
    a,b=st.columns(2);a.metric('월평균 환산 혜택',won(cv+(pv+sv)/12));b.metric('12개월 예상 경제적 혜택',won(cv*12+pv+sv))
    st.line_chart(hist,color=['#398653','#76a9d5','#d5ac4e','#344f38'])
    st.dataframe(hist.reset_index(),hide_index=True,width='stretch')
    st.download_button('월별 분석 CSV',hist.to_csv().encode('utf-8-sig'),'jakku_finance_12months.csv','text/csv')
    st.caption('카드 혜택·실적과 파킹 잔액·금리 12개월 유지 가정(조건부 상품 포함 시 연 환산은 가정값). 파킹은 기존 현금, 적금은 향후 소득으로 분리. 적금 이자는 만기에만 표시. 일반과세 15.4%, 단리, 원 단위 반올림. 카드 할인은 소비 절약액이지 투자수익이 아닙니다. 미산정 항목은 합계 제외.')
    st.subheader('06. 다른 금융상품도 찾아보기')
    tabs=st.tabs(['체크카드 전체','파킹통장 전체','적금 전체'])
    with tabs[0]: render_check_cards(data_dir)
    with tabs[1]:
        search=st.text_input('통장명·은행 검색',key='fin_park_search')
        sector=st.selectbox('금융권',['전체','1금융권','2금융권'],key='fin_park_sector')
        for p in parking:
            if search.casefold() not in (p['provider']+' '+p['name']).casefold() or sector!='전체' and p['sector']!=sector: continue
            with st.container(border=True):
                st.markdown('**'+p['provider']+' '+p['name']+'**');st.caption(p['sector']+' · '+p['as_of'])
                low=0; lines=[]
                for high,rate in p['tiers']:
                    lines.append(f"{low:,}원 초과 ~ {high:,}원 이하: 연 {rate:g}%" if high is not None else f"{low:,}원 초과분: 연 {rate:g}%")
                    low=high
                st.write(' / '.join(lines));st.caption(p['conditions'])
                gross=annual_parking(p,cash)
                if gross is not None: st.write(f'입력 예치금 기준 세후 월평균 {won(gross*TAX/12)} / 연 {won(gross*TAX)} (가입조건 충족 가정)')
                else: st.warning('보관 한도 초과')
                st.link_button('공식 상품·가입조건 확인',p['url'])
        st.caption('OK 두 상품은 대체 후보이며 동시에 보유하는 조합으로 계산하지 않습니다. 표시 금리는 저장된 공시 기준이며 자동 갱신되지 않습니다.')
    with tabs[2]:
        q=st.text_input('적금명·은행 검색',key='fin_save_search')
        for _,s in savings.iterrows():
            if q.casefold() not in (s['name']+' '+s['provider']).casefold(): continue
            with st.container(border=True):
                st.markdown('**'+s['provider']+' · '+s['name']+'**');st.caption(f"저장 금리 기준일 {s['rate_as_of']} · {s['rate_term_months']}개월 기준")
                st.write(f"기본 연 {s['base_rate']:g}% / 최고 연 {s['max_rate']:g}% · 월 {s['min_monthly']:,}~{s['max_monthly']:,}원")
                st.caption(s['conditions'])
                if monthly>0 and s['min_monthly']<=monthly<=s['max_monthly']:
                    st.write('세후 만기 기본 이자 '+won(saving_interest(monthly,int(s['rate_term_months']),s['base_rate'])*TAX))
                st.link_button('공식 상품 확인',s['source_url'])
        st.caption('기존 적금 데이터 유지. 현재 신규 가입·금리 재확인 필요. 저축은행 적금과 정기예금은 추가 수집 예정.')
        st.link_button('은행·저축은행 예적금 공시 전체 보기','https://finlife.fss.or.kr/')
