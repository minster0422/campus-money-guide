from pathlib import Path
import pandas as pd
import streamlit as st
from services.check_cards import load_check_cards, search_cards, estimate


def rate_text(b):
    if b['rate'] is not None: return f"{b['rate']:g}% {b['kind']}"
    if b['fixed'] is not None: return f"건당 {b['fixed']:,}원 {b['kind']}"
    return '별도 조건 확인'


def won(value, none='확인 필요'):
    return none if value is None else f'{value:,}원'


def render_check_cards(data_dir: Path):
    cards=load_check_cards(data_dir/'check_cards.json')
    st.markdown('<div class="eyebrow">자꾸아껴 · CHECK CARD</div>',unsafe_allow_html=True)
    st.title('내 생활에 맞는 체크카드')
    st.caption('자주 가는 가맹점, 할인·적립 유형과 전월 실적을 선택해 비교하세요. 신용카드는 포함하지 않습니다.')
    st.caption('공식 페이지 조회: 2026-12-03 · 저축은행 2종은 중앙회 공시 후보로 표시 · 발급 가능 여부 별도 확인')
    rules=[b for c in cards for b in c['rules']]
    with st.container(border=True):
        query=st.text_input('카드명·가맹점 검색',placeholder='예: 스타벅스, GS25, 넷플릭스, 올리브영')
        sectors=st.multiselect('금융회사 유형',list(dict.fromkeys(c['sector'] for c in cards)),placeholder='전체')
        issuers=st.multiselect('카드 발급사',sorted({c['issuer'] for c in cards}),placeholder='전체')
        categories=st.multiselect('혜택 업종',sorted({b['category'] for b in rules}),placeholder='카페 · 편의점 · 배달 · 대중교통 …')
        a,b,c=st.columns(3)
        kinds=a.multiselect('혜택 방식',['할인','캐시백','포인트'],placeholder='전체')
        min_rate=b.selectbox('최소 혜택률 (%)',[0,0.2,1,2,5,10],format_func=lambda x:'전체 (정액 포함)' if not x else f'{x:g}% 이상')
        prev_filter=c.selectbox('전월 실적 조건',[None,0,100000,200000,300000,500000],format_func=lambda x:'전체' if x is None else '무실적' if x==0 else f'{x//10000}만원 이하')
        st.caption('여러 업종 선택 시 하나 이상 일치하는 혜택을 표시합니다. 비율 필터를 적용하면 정액 혜택은 제외됩니다.')
    result=search_cards(cards,query=query,sectors=sectors,issuers=issuers,categories=categories,kinds=kinds,min_rate=min_rate,max_prev=prev_filter)
    with st.expander('나의 예상 월간·연간 혜택 계산',expanded=True):
        st.caption('같은 가맹점에서 같은 금액을 반복 결제하는 시나리오입니다. 카드 전체 혜택 합산이 아닙니다.')
        a,b,c=st.columns(3)
        prev=a.number_input('전월 인정 실적 (원)',min_value=0,max_value=10000000,value=200000,step=10000)
        amount=b.number_input('1회 결제 금액 (원)',min_value=0,max_value=10000000,value=10000,step=1000)
        times=c.number_input('월 결제 횟수',min_value=0,max_value=1000,value=4,step=1)
        conditions=st.checkbox('지정 결제 방식·가맹점 및 기타 조건을 충족한다고 가정',value=True)
        st.caption(f'해당 가맹점의 월 소비 가정: {amount*times:,}원. 포인트와 원화는 서로 비교하지 않습니다.')
    sort=st.radio('정렬',['기본순','혜택률 높은 순','월 예상 할인·캐시백 높은 순'],horizontal=True,key='check_card_sort')
    def score(pair):
        if sort=='혜택률 높은 순':return max((b['rate'] or 0 for b in pair[1]),default=0)
        return max((estimate(b,prev,amount,times,conditions_met=conditions) or 0 for b in pair[1] if b['kind']!='포인트' and not b.get('monthly_aggregate') and not b.get('daily_cap')),default=0)
    if sort!='기본순':result=sorted(result,key=score,reverse=True)
    st.subheader(f'체크카드 {len(result)}개 · 혜택 {sum(len(x[1]) for x in result)}개')
    if not result:st.info('조건에 일치하는 상품이 없습니다. 검색어 또는 필터를 변경해 주세요.')
    for card,benefits in result:
        with st.container(border=True):
            left,right=st.columns([4,1],vertical_alignment='center')
            left.markdown(f"### {card['name']}")
            left.caption(f"{card['issuer']} · {card['sector']} · {card['eligibility']}")
            right.link_button('공식 상품 보기 ↗',card['url'],width='stretch')
            st.caption(card['note'])
            rows=[]
            for rule in benefits:
                v=estimate(rule,prev,amount,times,conditions_met=conditions) if not rule.get('monthly_aggregate') and not rule.get('daily_cap') else None
                unit='P' if rule['kind']=='포인트' else '원'
                rows.append({'업종':rule['category'],'혜택 대상':rule['merchants'],'혜택':rate_text(rule),'전월 실적':won(rule['prev']) if rule['prev']!=0 else '없음','건당 최소':won(rule['minimum']) if rule['minimum']!=0 else '없음','월 한도':won(rule['cap'],'원문 확인' if not rule['calc'] else '없음'),'월 예상':f'{v:,}{unit}' if v is not None else '산정 제외','연 예상*':f'{v*12:,}{unit}' if v is not None and rule['annual'] else '산정 제외','조건':rule['note']})
            st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
    st.caption('* 연 예상은 같은 조건이 12개월 유지될 경우의 단순 환산액이며 보장되지 않습니다. 월별 통합한도·중복·포인트 소멸·거래 제외 조건은 공식 안내를 확인하세요. 조건 미확인 혜택은 상세 검색에서 계산하지 않습니다. FIT에서 조건을 확인한 경우 일부 상품을 비교할 수 있습니다.')
