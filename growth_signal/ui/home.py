"""홈 및 사전 설정 실험."""
import time
import streamlit as st
from growth_signal.src.data_generator import SimulationConfig, generate_data
from growth_signal.src.fault_injector import inject_faults
from growth_signal.src.validator import validate
from growth_signal.src.experiment_simulator import simulate_ab
from growth_signal.ui.navigation import navigate

SCENARIOS={
 '구매 이벤트 20% 누락':('purchase_missing',),
 '구매 이벤트 중복':('purchase_duplicate',),
 '모바일 구매 이벤트 수집 장애':('purchase_missing',),
 '누락 · 중복 · 구매 금액 오류':('purchase_missing','purchase_duplicate','value_error'),
 'A/B 실험군 구매 이벤트 누락':(),
}


def run_scenario(name: str) -> None:
    """기존 엔진으로 시나리오를 실행하고 결과를 세션에 보관한다."""
    if name=='A/B 실험군 구매 이벤트 누락':
        st.session_state.ab_result=simulate_ab(10000,.1,.12,.5,42)
        st.session_state['_ab_preset']=True
        navigate('A/B Experiment Simulator')
        return
    with st.status('가상 데이터를 만들고 품질을 진단하고 있습니다...',expanded=True) as progress:
        st.write('1 / 3 · 정상 주문과 이벤트 생성')
        data=generate_data(SimulationConfig())
        st.write('2 / 3 · 선택한 오류 주입')
        scope={'device_category':'mobile'} if name=='모바일 구매 이벤트 수집 장애' else None
        rate=1.0 if scope else .2
        corrupt,manifest=inject_faults(data['events'],list(SCENARIOS[name]),rate,42,scope)
        st.write('3 / 3 · 이벤트와 주문 원장 대조')
        started=time.perf_counter(); results=validate(corrupt,data['orders'],data['products'],data['order_items']); duration=time.perf_counter()-started
        for key in ['results','duration','corrupt','manifest']:
            st.session_state.pop(key,None)
        st.session_state['_reset_period']=True
        st.session_state.dataset=data; st.session_state.corrupt=corrupt; st.session_state.manifest=manifest
        st.session_state.results=results; st.session_state.duration=duration; st.session_state.scenario=name
        progress.update(label='실험과 품질 진단을 완료했습니다.',state='complete',expanded=False)
    navigate('Quality')


def open_public() -> None:
    """공개 CSV 선택 화면으로 이동한다."""
    st.session_state['explorer_source']='공개 데이터 CSV'
    navigate('Data Explorer')


def home() -> None:
    """처음 방문한 사용자에게 목적, 상태, 다음 행동을 안내한다."""
    st.caption('MARKSCOPE  /  고급 분석 및 실험')
    st.title('MARKSCOPE')
    st.subheader('마케팅 성과를 믿기 전에, 데이터부터 확인하세요.')
    st.write('주문 원장과 이벤트를 비교해 성과 변화가 수집 오류로 왜곡되었는지 살펴봅니다. 잘못된 측정은 광고 예산과 실험 결과에 대한 판단을 바꿀 수 있습니다.')
    left,right=st.columns([1.6,1],gap='large')
    with left:
        with st.container(border=True):
            st.markdown('#### 빠르게 분석 시작하기')
            st.write('가상 데이터에서 오류를 만들어 보고, 품질 진단과 비즈니스 영향을 한 번에 확인합니다.')
            scenario=st.selectbox('추천 실험 시나리오',list(SCENARIOS),key='home_scenario')
            st.caption('모든 시나리오는 가상 데이터입니다. 실제 고객 정보나 유료 서비스를 사용하지 않습니다.')
            if st.button('빠른 분석 시작',type='primary',key='quick_run'):
                try:
                    run_scenario(scenario); st.rerun()
                except (ValueError,KeyError,TypeError) as exc:
                    st.error(f'실험을 실행하지 못했습니다. 설정을 확인한 후 다시 시도하세요: {exc}')
        c1,c2=st.columns(2)
        c1.button('공개 데이터 분석 시작 →',on_click=open_public,use_container_width=True)
        c2.button('A/B 실험 분석 →',on_click=navigate,args=('A/B Experiment Simulator',),use_container_width=True)
    with right:
        with st.container(border=True):
            st.markdown('#### 현재 작업 상태')
            st.write('**가상 데이터** · '+('준비됨' if 'dataset' in st.session_state else '아직 준비되지 않음'))
            st.write('**공개 CSV** · '+('파일 준비됨' if 'public_bytes' in st.session_state else '업로드 전'))
            st.write('**테스트 로그** · '+('파일 준비됨' if 'trace_bytes' in st.session_state else '업로드 전'))
            st.write('**오류 실험** · '+('주입 완료' if 'manifest' in st.session_state else '실행 전'))
            st.write('**품질 진단** · '+('완료' if 'results' in st.session_state else '실행 전'))
            if st.session_state.get('scenario'): st.caption('최근 실험: '+st.session_state.scenario)
        st.markdown('#### 분석 순서')
        st.caption('01 데이터 준비  →  02 오류 설정  →  03 품질 진단  →  04 영향 분석  →  05 결과 확인')
        st.write('빠른 분석은 1–3단계를 자동으로 실행합니다. 직접 설정하려면 **오류 시뮬레이션**을 선택하세요.')
