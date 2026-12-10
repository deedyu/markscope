"""관측 사실과 마케팅 가설을 구분하는 업무 화면 및 보고서."""
import pandas as pd
import plotly.express as px
import streamlit as st
from growth_signal.src.exploration import metrics
from growth_signal.src.marketing_strategy import analyze_marketing
from growth_signal.ui.analytics import active_data


def _chart(case: dict) -> None:
    """제공된 근거만 차트에 그린다."""
    chart=case['chart']
    if chart.empty: return
    value='관측 이벤트 비율' if '관측 이벤트 비율' in chart else '관측 이벤트 수'
    fig=px.bar(chart,x='기간' if '기간' in chart else '항목',y=value,color='기간' if '기간' in chart else None,facet_col='항목' if '기간' in chart else None,facet_col_wrap=2 if '기간' in chart else 0,barmode='group',text_auto='.2%' if value=='관측 이벤트 비율' else '.3s')
    if '기간' in chart: fig.update_yaxes(matches=None,showticklabels=True)
    fig.update_layout(template='plotly_white',margin=dict(l=10,r=10,t=20,b=10),legend_title_text='')
    if value=='관측 이벤트 비율': fig.update_yaxes(tickformat='.1%')
    st.plotly_chart(fig,width='stretch')
    if 'device_counts' in case:
        table=case['device_counts'].copy(); table['구매/세션 시작 이벤트 비율']=table['구매/세션 시작 이벤트 비율'].map(lambda x:f'{x:.2%}')
        st.dataframe(table,hide_index=True,width='stretch')


def _overview(cases: list[dict]) -> None:
    rows=[{'문제 유형':c['business_problem'],'상태':c['status'],'관측 근거':c['confirmed_facts']} for c in cases]
    st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
    st.caption('기준 미충족은 문제가 없다는 증명이 아닙니다. 기준은 탐색용이며 통계적 유의성 검정이 아닙니다.')


def diagnosis() -> None:
    """관측한 마케팅 문제 후보와 그 근거를 보여준다."""
    st.header('성과 진단')
    st.write('유입, 구매, 프로모션, 요일과 기기의 관측 변화를 비교합니다.')
    report,data=active_data()
    if data is None or data.empty: return
    cases=analyze_marketing(data); _overview(cases)
    chosen=st.selectbox('살펴볼 문제',range(len(cases)),format_func=lambda i:cases[i]['business_problem'],key='marketing_diagnosis_case')
    case=cases[chosen]
    st.subheader(case['business_problem']); st.write('**관측된 사실:** '+case['confirmed_facts']); _chart(case)
    if case['status']=='관측됨':
        st.write('**원인 가설:** '+case['possible_causes'])
        st.write('**추가 확인:** '+case['missing_evidence'])
    else: st.info('탐색 기준을 충족하지 않았거나 자료가 부족합니다. 원인이나 문제가 없다고 확정할 수 없습니다.')
    st.caption(case['limitations'])


def strategies() -> None:
    """관측된 사례에 연결된 제안과 미실행 A/B 설계를 표시한다."""
    st.header('마케팅 전략')
    st.write('관측된 문제를 출발점으로 다음 행동을 설계합니다. 모든 전략은 검증 전 가설입니다.')
    report,data=active_data()
    if data is None or data.empty: return
    cases=analyze_marketing(data); observed=[i for i,c in enumerate(cases) if c['status']=='관측됨']
    eligible=[i for i,c in enumerate(cases) if c['status']!='판단 불가']
    if not eligible:
        _overview(cases); st.info('전략을 연결할 탐색 기준 충족 사례가 없습니다. 기간과 데이터 범위를 확인하세요.'); return
    selected=st.selectbox('전략을 검토할 분석 사례',eligible,index=eligible.index(observed[0]) if observed else 0,format_func=lambda i:cases[i]['business_problem']+' · '+cases[i]['status'],key='marketing_strategy_case')
    c=cases[selected]
    if c['status']=='기준 미충족': st.info('탐색 기준을 충족하지 않았습니다. 아래는 문제가 발견됐다는 뜻이 아닌 조건부 검토 계획입니다.')
    st.subheader('1 · 비즈니스 문제와 근거'); st.write('**검토 주제:** '+c['business_problem']+' · '+c['status']); st.write('**관측된 사실:** '+c['confirmed_facts']); _chart(c)
    st.subheader('2 · 해석과 확인할 가설'); st.write('**가능한 원인 · 미확정:** '+c['possible_causes']); st.write('**추가로 필요한 데이터:** '+c['missing_evidence'])
    st.subheader('3 · 목표와 전략 제안'); st.write('**마케팅 목표:** '+c['marketing_goal']); st.write('**타깃 고객 후보:** '+c['target_candidate']); st.write('**권장 전략:** '+c['strategy']); st.write('**메시지·콘텐츠 방향:** '+c['message_direction']); st.write('**캠페인 실행안:** '+c['campaign_plan'])
    st.subheader('4 · 검증할 실험 계획'); st.caption('실험 미실행 · 아래 내용은 계획이며 실제 성과가 아닙니다.')
    st.write('**가설:** '+c['hypothesis']); st.write('**대상·자격 조건:** '+c['eligibility']); st.write('**대조군과 실험군:** '+c['comparison']); st.write('**변경할 요소:** '+c['change']); st.write('**주요 KPI:** '+c['primary_kpi']); st.write('**보조·안전 지표:** '+c['guardrail']); st.write('**해석·의사결정 기준:** '+c['decision'])
    st.caption(c['limitations'])


def _text_chart(case: dict) -> str:
    """각 이벤트의 실제 값을 막대로 표현한다. 이벤트별 축은 독립적이다."""
    frame=case['chart']
    if frame.empty: return '관측할 그래프 데이터 없음.'
    value='관측 이벤트 비율' if '관측 이벤트 비율' in frame else '관측 이벤트 수'
    lines=[]
    group=frame.groupby('항목',sort=False) if '기간' in frame else [('관측',frame)]
    for label,part in group:
        numbers=pd.to_numeric(part[value],errors='coerce'); maximum=numbers.max()
        for (_,row),number in zip(part.iterrows(),numbers):
            if pd.isna(number): continue
            length=round(16*number/maximum) if pd.notna(maximum) and maximum>0 else 0
            item=f"{label} · {row['기간']}" if '기간' in frame else str(row['항목'])
            rendered=f'{number:.2%}' if value=='관측 이벤트 비율' else f'{number:,.1f}건'
            lines.append(f"- {item}: `{'█'*length or '·'}` {rendered}")
    return '\n'.join(lines) or '관측할 그래프 데이터 없음.'


def render_report(source: str, data: pd.DataFrame, selected: list[dict]) -> str:
    """보고서에 입력 데이터의 관측 결과와 미실행 계획만 기록한다."""
    m=metrics(data); count=lambda x: f'{x:,.0f}' if pd.notna(x) else '평가 불가'
    ratio=f"{m['purchase_per_session_start']:.2%}" if m['purchase_per_session_start'] is not None else '평가 불가'
    lines=['# MARKSCOPE 마케팅 분석 보고서',
           '## 1. 분석 목적\n고객 행동을 해석하고 검증 가능한 마케팅 행동을 계획합니다.',
           f"## 2. 데이터 출처와 기간\n출처: {source}\n\n기간: {data.date.min().date()} ~ {data.date.max().date()}",
           f"## 3. 핵심 마케팅 지표\n관측 이벤트 {count(m['events'])}건 · 세션 시작 {count(m['session_start'])}건 · 구매 이벤트 {count(m['purchase'])}건 · 구매 이벤트/세션 시작 이벤트 {ratio}. 이 비율은 고유 세션 전환율이 아닙니다.",
           '## 4. 주요 비즈니스 문제\n'+('\n'.join(f"- {c['business_problem']}: {c['status']}" for c in selected) or '선택한 사례가 없습니다.'),
           '## 5. 고객 행동 및 관측 근거\n막대는 각 지표 내에서만 크기를 비교합니다.\n'+('\n\n'.join(f"### {c['business_problem']}\n{c['confirmed_facts']}\n\n{_text_chart(c)}" for c in selected) or '선택한 관측 근거가 없습니다.'),
           '## 6. 원인 가설\n'+('\n'.join(f"- {c['business_problem']} ({c['status']}): {c['possible_causes']}" for c in selected if c['status']!='판단 불가') or '근거가 충분한 원인 가설 없음.'),
           '## 7. 마케팅 개선 전략\n'+('\n'.join(f"- {c['business_problem']} ({c['status']}, 조건부 제안): {c['strategy']} 타깃: {c['target_candidate']}" for c in selected if c['status']!='판단 불가') or '검증할 전략 없음.'),
           '## 8. 캠페인 및 실험 계획\n'+('\n'.join(f"- {c['campaign_plan']} 가설: {c['hypothesis']} 대상·자격: {c['eligibility']} 비교: {c['comparison']} 변경: {c['change']} 추가 자료: {c['missing_evidence']} 상태: 미실행." for c in selected if c['status']!='판단 불가') or '실험 미계획.'),
           '## 9. KPI 및 성과 검증 계획\n'+('\n'.join(f"- 주요 KPI: {c['primary_kpi']}. 안전 지표: {c['guardrail']}. {c['decision']}" for c in selected if c['status']!='판단 불가') or '추가 데이터 확인 필요.'),
           '## 10. 데이터 신뢰성 및 분석 한계\n집계는 고유 고객과 순차 여정을 식별하지 못합니다. 독립 원장이나 광고비가 없으면 실제 구매 누락, 매출 오차 및 광고 수익성은 판단할 수 없습니다. 수집 누락, 난독화, 기간 경계와 이벤트 정의를 확인하세요. 원인과 전략 성과는 미확정입니다.']
    return '\n\n'.join(lines)+'\n'


def report_page() -> None:
    """선택한 사례와 근거를 검토하고 Markdown으로 내보낸다."""
    st.header('분석 보고서')
    st.write('현재 선택 범위의 관측값과 검증 전 전략을 정리합니다.')
    report,data=active_data()
    if data is None or data.empty: return
    cases=analyze_marketing(data)
    selected=st.multiselect('보고서에 포함할 사례',range(len(cases)),default=[i for i,c in enumerate(cases) if c['status']=='관측됨'],format_func=lambda i:cases[i]['business_problem'])
    chosen=[cases[i] for i in selected]
    for c in chosen:
        with st.expander(c['business_problem']+' · '+c['status']):
            st.write('**관측 근거:** '+c['confirmed_facts']); _chart(c)
    result=render_report(report['source'],data,chosen)
    st.markdown(result)
    st.download_button('마케팅 보고서 Markdown 다운로드',result,'markscope_report.md',mime='text/markdown')
    st.caption('화면에서는 인터랙티브 그래프를, Markdown에서는 수치와 간단한 막대를 제공합니다. 이미지 자동 삽입은 지원하지 않습니다.')
