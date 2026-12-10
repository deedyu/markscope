"""관측된 집계에서 검토할 마케팅 가설을 만드는 설명 가능한 규칙.

원시/집계 공통 표준화 열 date, event_name, device_category, count를 입력받는다.
집계 이벤트 비율은 세션 또는 사용자 전환율이 아니며 원인이나 결과를 확정하지 않는다.
"""
from typing import Any
import pandas as pd

LIMIT='관측 이벤트 건수 기준이며 고유 사용자·세션, 순차 경로와 인과 효과를 알 수 없습니다. 공개 샘플은 난독화되었고 독립 주문 원장·광고비가 없습니다.'
TEMPLATES={
 'A':{'title':'유입 대비 구매 성과 변화','hypothesis':'유입 구성, 상품 정보나 구매 과정이 달라졌거나 측정 범위에 차이가 있을 수 있습니다.',
      'needed':'유입 채널별 세션·고유 구매자, 상품별 경로, 태그 변경·동의·주문 원장', 'goal':'구매 여정의 마찰을 파악하고 측정 가능한 구매 행동 개선',
      'target':'구매를 시작했으나 완료하지 않은 세션 후보. 현재 집계로 개별 고객을 식별할 수 없습니다.',
      'strategy':'상품 상세부터 결제까지 마찰을 조사하고 정보·안내 개선안을 소규모로 검증합니다.',
      'content':'배송·반품 조건과 상품 핵심 정보를 명확하게 전달하는 메시지 후보', 'campaign':'구매 단계별 문제를 조사한 뒤 상세 페이지 안내 문구를 비교합니다.',
      'hypothesis_test':'상품 상세의 구매 관련 안내를 명확하게 하면 구매 세션 비율이 개선될 수 있다.', 'primary':'고유 세션 기준 구매 전환율',
      'guardrail':'결제 오류율, 환불률, 이벤트 누락 및 세션당 매출', 'change':'상품 상세 구매 안내의 표현과 위치'},
 'B':{'title':'프로모션 관심과 구매의 불균형','hypothesis':'프로모션 메시지와 연결 상품의 기대 차이, 구매 과정 또는 측정 차이가 있을 수 있습니다.',
      'needed':'프로모션 노출·클릭 연결, 랜딩 페이지, 상품 구성, 캠페인 일정 및 독립 주문 원장', 'goal':'관심 이후 상품 탐색과 구매 여정의 관련성 검증',
      'target':'프로모션에 반응한 세션 후보. 현재 집계로 개인 또는 실제 관심 고객을 식별할 수 없습니다.',
      'strategy':'프로모션 메시지와 연결 상품의 일관성을 점검하고 랜딩 페이지를 비교합니다.',
      'content':'혜택 조건과 연결 상품을 명확히 안내하는 메시지 후보', 'campaign':'프로모션 랜딩의 상품·혜택 설명을 두 가지 방식으로 테스트합니다.',
      'hypothesis_test':'프로모션에서 약속한 혜택을 랜딩에 일관되게 표시하면 구매 세션 비율이 개선될 수 있다.', 'primary':'프로모션 유입의 고유 세션 기준 구매 전환율',
      'guardrail':'상품 조회율, 취소·환불률 및 이벤트 수집 완전성', 'change':'프로모션 랜딩의 혜택·상품 설명'},
 'C':{'title':'요일별 고객 행동 차이','hypothesis':'요일별 방문 맥락, 운영 일정 또는 측정 범위 차이가 관측량에 영향을 줄 수 있습니다.',
      'needed':'프로모션·공휴일 일정, 유입 채널, 일별 고유 세션 및 정상 수집 여부', 'goal':'요일별로 고객에게 적합한 콘텐츠와 접점을 검증',
      'target':'요일별 방문 세션 후보. 집계만으로 방문자 특성이나 개인을 식별할 수 없습니다.',
      'strategy':'요일별 방문 맥락을 확인하고 콘텐츠 노출 시간과 메시지를 비교합니다.',
      'content':'요일별 고객의 정보 탐색 상황을 확인할 수 있는 콘텐츠 가설', 'campaign':'동일한 대상 조건에서 요일별 콘텐츠 편성의 반응 차이를 측정합니다.',
      'hypothesis_test':'요일별 방문 맥락에 맞춘 콘텐츠가 상품 조회 세션 비율을 높일 수 있다.', 'primary':'노출된 고유 세션의 상품 조회 비율',
      'guardrail':'노출 수집률, 구매 세션 비율 및 이탈 지표', 'change':'콘텐츠의 노출 요일 또는 안내 문구'},
 'D':{'title':'기기별 고객 행동 차이','hypothesis':'기기별 방문 목적, 화면 사용성 또는 이벤트 수집 방식이 다를 수 있습니다.',
      'needed':'기기별 고유 세션과 구매자, 화면 크기·브라우저, 결제 오류, 동의·수집 상태', 'goal':'기기별 구매 여정의 사용성과 측정 신뢰성 확인',
      'target':'비교 대상 기기로 접속한 세션 후보. 기기 집계만으로 고객 특성을 식별할 수 없습니다.',
      'strategy':'기기별 상품 상세와 결제 과정을 점검하고 불편이 확인된 단계의 개선안을 시험합니다.',
      'content':'작은 화면에서도 확인 가능한 상품·결제 안내 문구 후보', 'campaign':'해당 기기의 상품 상세 또는 결제 단계에서 안내 디자인을 비교합니다.',
      'hypothesis_test':'기기별 구매 단계의 안내를 개선하면 해당 기기의 구매 세션 비율이 개선될 수 있다.', 'primary':'기기별 고유 세션 기준 구매 전환율',
      'guardrail':'결제 오류율, 페이지 반응 속도, 이벤트 누락 및 환불률', 'change':'기기별 구매 단계의 안내 또는 화면 구성'},
}


def _case(code: str, status: str, facts: str, chart: pd.DataFrame | None=None) -> dict[str,Any]:
    spec=TEMPLATES[code]
    return {'id':code,'status':status, 'business_problem':spec['title'], 'confirmed_facts':facts,
            'chart':chart if chart is not None else pd.DataFrame(columns=['항목','관측 이벤트 수']),
            'possible_causes':spec['hypothesis'], 'missing_evidence':spec['needed'], 'marketing_goal':spec['goal'],
            'target_candidate':spec['target'], 'strategy':spec['strategy'], 'message_direction':spec['content'],
            'campaign_plan':spec['campaign'], 'hypothesis':spec['hypothesis_test'], 'primary_kpi':spec['primary'],
            'guardrail':spec['guardrail'], 'change':spec['change'], 'limitations':LIMIT,
            'experiment_status':'미실행', 'comparison':'무작위 배정 대조군 A와 변경안 B를 동일한 자격 조건으로 비교',
            'eligibility':'개별 식별·동의·중복 배정과 실험 기간을 사전에 정의하고 확인',
            'decision':'배정 및 측정 무결성, 사전 정의한 효과 크기·표본 및 안전 지표를 함께 확인해 담당자가 판단'}


def _coverage(frame: pd.DataFrame, name: str, start: pd.Timestamp, end: pd.Timestamp) -> bool:
    """각 비교 구간의 이벤트 날짜가 모두 관측되어야 전체 기간으로 비교한다."""
    days=(end-start).days+1
    subset=frame[(frame.event_name==name)&frame.date.between(start,end)]
    return not subset.empty and subset['count'].notna().all() and subset.date.dt.normalize().nunique()==days


def analyze_marketing(frame: pd.DataFrame) -> list[dict[str,Any]]:
    """기간별·요일별·기기별 후보를 반환한다. 미관측일은 0으로 채우지 않는다."""
    names=set(frame.event_name.dropna().astype(str)) if 'event_name' in frame else set()
    dates=frame.date.dropna() if 'date' in frame else pd.Series(dtype='datetime64[ns]')
    if frame.empty or dates.empty:
        return [_case(c,'판단 불가','유효한 날짜와 이벤트가 없습니다.') for c in 'ABCD']
    start=dates.min().normalize(); end=dates.max().normalize(); days=(end-start).days+1
    span=days//2; split=end-pd.Timedelta(days=span-1); prev_start=split-pd.Timedelta(days=span)
    prev_end=split-pd.Timedelta(days=1); pairs={}; valid=span>=7
    for name in ['session_start','purchase','view_promotion','select_promotion','view_item']:
        if valid and name in names and _coverage(frame,name,prev_start,prev_end) and _coverage(frame,name,split,end):
            first=frame.loc[(frame.event_name==name)&frame.date.between(prev_start,prev_end),'count'].sum()
            last=frame.loc[(frame.event_name==name)&frame.date.between(split,end),'count'].sum()
            pairs[name]=(first,last,(last/first-1) if first>0 else None)
    cases=[]; session=pairs.get('session_start'); purchase=pairs.get('purchase')
    if not session or not purchase or session[2] is None or purchase[2] is None:
        cases.append(_case('A','판단 불가','동일 길이의 이전·최근 기간에 세션 시작과 구매 이벤트의 충분한 날짜별 관측이 필요합니다.'))
    else:
        flag=purchase[2]<0 and purchase[2]<session[2]-.10
        fact=f"이전 {prev_start.date()}부터 {prev_end.date()}까지, 최근 {split.date()}부터 {end.date()}까지 각 {span}일 비교: 세션 시작 {session[0]:,.0f}→{session[1]:,.0f}건 ({session[2]:+.1%}), 구매 {purchase[0]:,.0f}→{purchase[1]:,.0f}건 ({purchase[2]:+.1%}). 차이 기준 10%p."
        chart=pd.DataFrame([{'항목':'세션 시작','기간':'이전','관측 이벤트 수':session[0]},{'항목':'세션 시작','기간':'최근','관측 이벤트 수':session[1]},{'항목':'구매','기간':'이전','관측 이벤트 수':purchase[0]},{'항목':'구매','기간':'최근','관측 이벤트 수':purchase[1]}])
        cases.append(_case('A','관측됨' if flag else '기준 미충족',fact,chart))
    required=['view_promotion','select_promotion','view_item','session_start','purchase']
    if any(n not in pairs or pairs[n][2] is None for n in required):
        cases.append(_case('B','판단 불가','두 비교 기간에 프로모션 조회·선택, 상품 조회, 세션 시작과 구매 이벤트의 날짜별 관측이 모두 필요합니다.'))
    else:
        promo0=pairs['view_promotion'][0]+pairs['select_promotion'][0]; promo1=pairs['view_promotion'][1]+pairs['select_promotion'][1]
        growth=promo1/promo0-1 if promo0>0 else None
        if growth is None: cases.append(_case('B','판단 불가','이전 기간의 프로모션 관심 이벤트가 0건입니다.'))
        else:
            flag=growth>0 and purchase[2]<growth-.10
            fact=f"이전 {prev_start.date()}부터 {prev_end.date()}까지, 최근 {split.date()}부터 {end.date()}까지 각 {span}일 비교: 프로모션 조회·선택 합 {promo0:,.0f}→{promo1:,.0f}건 ({growth:+.1%}), 구매 {purchase[0]:,.0f}→{purchase[1]:,.0f}건 ({purchase[2]:+.1%}). 합계는 고유 고객이 아닙니다."
            fact+=f" 상품 조회 {pairs['view_item'][0]:,.0f}→{pairs['view_item'][1]:,.0f}건 ({pairs['view_item'][2]:+.1%}), 세션 시작 {session[0]:,.0f}→{session[1]:,.0f}건 ({session[2]:+.1%})."
            labels={'view_promotion':'프로모션 조회','select_promotion':'프로모션 선택','view_item':'상품 조회','session_start':'세션 시작','purchase':'구매'}
            chart=pd.DataFrame([{'항목':labels[name],'기간':period,'관측 이벤트 수':pairs[name][index]} for name in required for period,index in [('이전',0),('최근',1)]])
            cases.append(_case('B','관측됨' if flag else '기준 미충족',fact,chart))
    daily=frame[frame.event_name.eq('session_start')].groupby('date',as_index=False)['count'].sum(min_count=1)
    if len(daily)<14 or frame.loc[frame.event_name.eq('session_start'),'count'].isna().any() or daily['count'].isna().any() or daily.date.nunique()!=days:
        cases.append(_case('C','판단 불가','14일 이상의 연속된 일별 세션 시작 관측값이 필요합니다.'))
    else:
        daily['유형']=daily.date.dt.day_of_week.map(lambda x:'주말' if x>=5 else '평일')
        groups=daily.groupby('유형')['count'].agg(['mean','std','count'])
        if not {'평일','주말'} <= set(groups.index) or groups.loc['평일','count']<2 or groups.loc['주말','count']<2 or groups.loc['평일','mean']<=0:
            cases.append(_case('C','판단 불가','평일과 주말 각각 2일 이상의 관측과 양의 평일 기준이 필요합니다.'))
        else:
            weekday=groups.loc['평일','mean']; weekend=groups.loc['주말','mean']; delta=weekend/weekday-1
            fact=f"관측 일평균 세션 시작: 평일 {weekday:,.1f}건, 주말 {weekend:,.1f}건 ({delta:+.1%}); 표준편차 평일 {groups.loc['평일','std']:,.1f}, 주말 {groups.loc['주말','std']:,.1f}건."
            daily['요일']=daily.date.dt.day_of_week
            chart=daily.groupby('요일',as_index=False)['count'].mean().rename(columns={'요일':'항목','count':'관측 이벤트 수'})
            chart['항목']=chart['항목'].map(dict(enumerate(['월','화','수','목','금','토','일'])))
            cases.append(_case('C','관측됨' if abs(delta)>=.10 else '기준 미충족',fact,chart))
    if days<7 or 'device_category' not in frame or not {'session_start','purchase'}<=names:
        cases.append(_case('D','판단 불가','최소 7일의 기기별 세션 시작 및 구매 이벤트가 필요합니다.'))
    else:
        subset=frame[frame.event_name.isin(['session_start','purchase']) & frame.device_category.notna()]
        complete_devices=[]
        for device,group in subset.groupby('device_category'):
            if all(_coverage(group,name,start,end) for name in ('session_start','purchase')): complete_devices.append(device)
        subset=subset[subset.device_category.isin(complete_devices)]
        table=subset.pivot_table(index='device_category',columns='event_name',values='count',aggfunc=lambda x:x.sum(min_count=1))
        if not {'session_start','purchase'} <= set(table.columns): cases.append(_case('D','판단 불가','기기별 세션 시작과 구매가 모두 필요합니다.'))
        else:
            table=table.dropna(subset=['session_start','purchase']); table=table[(table.session_start>=30)&(table.purchase>=5)].copy()
            if len(table)<2: cases.append(_case('D','판단 불가','전체 기간의 두 이벤트가 매일 관측되고 세션 시작 30건·구매 5건 이상인 기기가 두 개 이상 필요합니다.'))
            else:
                table['ratio']=table.purchase/table.session_start; high=table['ratio'].idxmax(); low=table['ratio'].idxmin()
                diff=table.loc[high,'ratio']-table.loc[low,'ratio']
                included=', '.join(str(x) for x in table.index)
                excluded=sorted(set(subset.device_category.dropna()) - set(table.index))
                all_devices=set(frame.device_category.fillna('미상').astype(str))
                excluded=sorted(all_devices-set(str(x) for x in table.index))
                suffix=f" 평가 기기: {included}. 제외 기기: {', '.join(excluded) or '없음'}."
                fact=f"구매 이벤트/세션 시작 이벤트 비율: {high} {table.loc[high,'ratio']:.2%}, {low} {table.loc[low,'ratio']:.2%}; 차이 {diff:.2%}p. 고유 세션 전환율이 아닙니다."+suffix
                chart=table.reset_index()[['device_category','ratio']].rename(columns={'device_category':'항목','ratio':'관측 이벤트 비율'})
                case=_case('D','관측됨' if diff>=.01 else '기준 미충족',fact,chart)
                case['device_counts']=table.reset_index()[['device_category','session_start','purchase','ratio']].rename(columns={'device_category':'기기','session_start':'세션 시작 이벤트','purchase':'구매 이벤트','ratio':'구매/세션 시작 이벤트 비율'})
                cases.append(case)
    return cases
