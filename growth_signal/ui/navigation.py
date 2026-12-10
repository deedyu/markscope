"""일반 업무와 개발자 실험을 분리한 세로형 내비게이션."""
import streamlit as st

LAB={'데이터 품질 및 이상 진단':'Diagnostics','기술적 장애 대응 보고서':'Reports','실험 시나리오':'홈','오류 시뮬레이션':'Fault Injection Lab','실험 품질 진단':'Quality','실험 영향 분석':'Impact Analyzer','실험 이상 징후':'Incident Center','A/B 실험 분석':'A/B Experiment Simulator','시스템 성능 평가':'Test Results','사용 가이드':'Guide','기술 문서':'Docs'}
MAIN={'📊 성과 개요':'Dashboard','👥 고객 행동 분석':'Analysis','🔎 성과 진단':'MarketingDiagnosis','💡 마케팅 전략':'Strategy','📋 분석 보고서':'MarketingReport','🗂 데이터 관리':'Manage','🧪 고급 분석 및 실험':'Lab','❔ 사용 가이드':'Guide'}
# 이전 코드에서 사용하는 명칭과 내부 화면 ID를 보존한다.
GROUPS={'모니터링':{'통합 대시보드':'Dashboard','데이터 가져오기':'Import'},'데이터와 문서':{'데이터 관리':'Data Explorer','기술 문서':'Docs','사용 가이드':'Guide'},'Research Lab':LAB}


def navigate(page: str) -> None:
    """다음 실행에서 화면을 변경한다."""
    st.session_state['_pending_page']=page


def _clear_override() -> None:
    st.session_state.pop('_legacy_override',None)


def sidebar() -> str:
    """안정적인 Streamlit 라디오와 선택 상자를 사용한다."""
    target=st.session_state.pop('_pending_page',None)
    if target:
        st.session_state.pop('_legacy_override',None)
        if target == 'Guide':
            st.session_state['main_nav']='❔ 사용 가이드'
        elif target in LAB.values():
            st.session_state['main_nav']='🧪 고급 분석 및 실험'
            st.session_state['lab_nav']=next(k for k,v in LAB.items() if v==target)
        elif target in ('Import','Capability'): st.session_state['main_nav']='🗂 데이터 관리'
        elif target not in MAIN.values() and target not in ('Docs','Guide'):
            st.session_state['main_nav']='🧪 고급 분석 및 실험'
            st.session_state['_legacy_override']=target
        else: st.session_state['main_nav']=next((k for k,v in MAIN.items() if v==target),'📊 성과 개요')
        st.session_state['legacy_menu']=target
    st.sidebar.markdown('### ◈ MARKSCOPE')
    st.sidebar.caption('FROM CUSTOMER DATA TO MARKETING ACTION')
    selection=st.sidebar.radio('메뉴',list(MAIN),key='main_nav',label_visibility='collapsed',on_change=_clear_override)
    page=MAIN[selection]
    if page=='Lab':
        label=st.sidebar.selectbox('연구실 기능',list(LAB),key='lab_nav',on_change=_clear_override); page=LAB[label]
    page=st.session_state.get('_legacy_override',page)
    st.session_state['legacy_menu']=page
    st.sidebar.caption('시연 데이터와 실제 업로드는 별도로 관리합니다.')
    return page


def steps(page: str) -> None:
    """기존 호출과의 호환성을 유지한다."""
    return None
