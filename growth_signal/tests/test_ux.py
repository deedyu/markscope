"""새 내비게이션과 사전 설정 실험의 사용자 흐름."""
from growth_signal.tests.ui_helpers import choose
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from growth_signal.ui.home import SCENARIOS

APP=str(Path(__file__).resolve().parents[1]/'app.py')

@pytest.mark.parametrize('scenario',list(SCENARIOS))
def test_quick_scenarios(scenario: str) -> None:
    app=AppTest.from_file(APP,default_timeout=30).run()
    assert app.title[0].value=='MARKSCOPE'
    choose(app,'실험 시나리오')
    app.selectbox[0].set_value(scenario).run()
    app.button[0].click().run()
    assert not app.exception
    if scenario=='A/B 실험군 구매 이벤트 누락':
        assert app.session_state['legacy_menu']=='A/B Experiment Simulator'
        assert len(app.dataframe)==1
    else:
        assert app.session_state['legacy_menu']=='Quality'
        assert len(app.session_state['manifest'])>0 and 'results' in app.session_state
        if scenario=='모바일 구매 이벤트 수집 장애':
            assert all(x['device_category']=='mobile' for x in app.session_state['manifest'].affected_scope)


def test_navigation_and_reset():
    app=AppTest.from_file(APP,default_timeout=30).run()
    choose(app,'실험 시나리오')
    app.button[0].click().run()
    assert not app.exception and app.session_state['legacy_menu']=='Quality'
    app.button[-1].click().run()
    assert not app.exception and app.session_state['legacy_menu']=='Impact Analyzer'
    choose(app,'실험 이상 징후')
    assert not app.exception and app.session_state['legacy_menu']=='Incident Center'
    choose(app,'시스템 성능 평가')
    assert not app.exception and app.session_state['legacy_menu']=='Test Results'
    choose(app,'기술 문서')
    assert not app.exception and app.session_state['legacy_menu']=='Docs'
    choose(app,'사용 가이드')
    assert not app.exception and app.session_state['legacy_menu']=='Guide'
    choose(app,'오류 시뮬레이션')
    reset=next(button for button in app.button if button.label=='시뮬레이션 초기화')
    reset.click().run()
    assert not app.exception and 'dataset' not in app.session_state and 'results' not in app.session_state


def test_rerun_quick_scenario_replaces_existing_data():
    app=AppTest.from_file(APP,default_timeout=30).run()
    choose(app,'실험 시나리오')
    app.button[0].click().run()
    choose(app,'실험 시나리오')
    app.selectbox[0].set_value('구매 이벤트 중복').run()
    app.button[0].click().run()
    assert not app.exception and set(app.session_state['manifest'].fault_type)=={'purchase_duplicate'}


def test_ab_preset_inputs_match_results_and_invalidate():
    app=AppTest.from_file(APP,default_timeout=30).run()
    choose(app,'실험 시나리오')
    app.selectbox[0].set_value('A/B 실험군 구매 이벤트 누락').run()
    app.button[0].click().run()
    assert not app.exception
    assert app.number_input[0].value==10000 and app.slider[2].value==.5
    assert app.session_state['ab_result'].iloc[1]['configured_missing_rate']==.5
    app.slider[2].set_value(.3).run()
    assert not app.exception and 'ab_result' not in app.session_state


def test_initial_and_scenario_active_navigation():
    app=AppTest.from_file(APP,default_timeout=30).run()
    assert app.sidebar.radio[0].value=='📊 성과 개요'
    choose(app,'실험 시나리오')
    app.button[0].click().run()
    assert not app.exception and app.sidebar.selectbox[0].value=='실험 품질 진단'


def test_external_preview_and_trace_results_survive_navigation():
    app=AppTest.from_file(APP,default_timeout=30).run()
    fixture=Path(__file__).parent/'fixtures'
    app.session_state['public_bytes']=(fixture/'public_daily_fixture.csv').read_bytes()
    app.session_state['public_name']='fixture.csv'
    choose(app,'데이터 관리')
    assert not app.exception and len(app.dataframe)==1
    choose(app,'사용 가이드')
    choose(app,'데이터 관리')
    assert not app.exception and len(app.dataframe)==1
    app.session_state['trace_bytes']=(fixture/'datalayer_fixture.json').read_bytes()
    app.session_state['trace_name']='trace.json'
    next(radio for radio in app.radio if radio.label=='데이터 출처').set_value('테스트 이벤트 로그').run()
    next(x for x in app.button if x.label=='추적 로그 검증').click().run()
    assert not app.exception and 'trace_results' in app.session_state
    choose(app,'사용 가이드')
    choose(app,'데이터 관리')
    next(radio for radio in app.radio if radio.label=='데이터 출처').set_value('테스트 이벤트 로그').run()
    assert not app.exception and 'trace_results' in app.session_state


def test_advanced_regeneration_clears_previous_findings():
    app=AppTest.from_file(APP,default_timeout=30).run()
    choose(app,'실험 시나리오')
    app.button[0].click().run()
    assert 'results' in app.session_state
    choose(app,'오류 시뮬레이션')
    app.number_input[0].set_value(20)
    next(x for x in app.button if x.label=='정상 데이터 생성').click().run()
    assert not app.exception and 'results' not in app.session_state and 'manifest' not in app.session_state


@pytest.mark.parametrize(('label','target'),[('공개 데이터 분석 시작 →','Data Explorer'),('A/B 실험 분석 →','A/B Experiment Simulator')])
def test_home_shortcuts(label: str,target: str) -> None:
    app=AppTest.from_file(APP,default_timeout=30).run()
    choose(app,'실험 시나리오')
    next(button for button in app.button if button.label==label).click().run()
    assert not app.exception and app.session_state['legacy_menu']==target
    if target=='Data Explorer':
        assert any('PUBLIC DATA MODE' in caption.value for caption in app.caption)
