"""사용 가이드 진입 및 화면 도움말 회귀 검증."""
from pathlib import Path
import json
from streamlit.testing.v1 import AppTest
from growth_signal.src.monitoring import load_event_csv
from growth_signal.src.data_loader import datalayer_to_events, load_public_csv
from growth_signal.src.public_data_adapter import adapt_bigquery_json

APP = str(Path(__file__).resolve().parents[1] / 'app.py')


def test_guide_navigation_and_content():
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert app.sidebar.radio[0].options[-1] == '❔ 사용 가이드'
    app.sidebar.radio[0].set_value('❔ 사용 가이드').run()
    assert not app.exception
    labels = [e.label for e in app.expander]
    for label in ['처음 시작하기 및 전체 사용 순서', '5가지 데이터 입력 형식과 예시',
                  '성과 개요 사용법', '고객 행동 분석 사용법', '성과 진단 사용법',
                  '마케팅 전략 사용법', '분석 보고서 사용법', '고급 분석 및 실험 사용법',
                  '마케팅 및 데이터 분석 용어 사전', '자주 묻는 질문과 오류 해결']:
        assert label in labels


def test_each_main_screen_has_collapsed_help_without_data():
    app = AppTest.from_file(APP, default_timeout=30).run()
    for name in ['📊 성과 개요', '👥 고객 행동 분석', '🔎 성과 진단', '💡 마케팅 전략',
                 '📋 분석 보고서', '🗂 데이터 관리', '🧪 고급 분석 및 실험']:
        app.sidebar.radio[0].set_value(name).run()
        assert not app.exception
        assert any(e.label == '사용 방법' and not e.proto.expanded for e in app.expander)


def test_documented_example_formats_are_importable():
    raw = b'event_name,event_timestamp,user_pseudo_id,session_id\npage_view,2024-01-01T10:00:00Z,anon-1,s1\n'
    public = b'event_name,event_date,user_pseudo_id\npage_view,2020-11-01,user-1\n'
    daily = b'event_date,event_name,device_category,events,users\n2020-11-01,page_view,mobile,120,80\n'
    assert len(load_event_csv(raw)[0]) == len(load_event_csv(public)[0]) == 1
    assert len(load_public_csv(daily, '일별 집계')[0]) == 1
    trace = [{'event':'view_item','event_timestamp':'2024-01-01T10:00:00Z','ecommerce':{'currency':'KRW','items':[]}}]
    bq = [{'event_name':'page_view','event_timestamp':1604188800000000,'event_date':'20201101','event_params':[],'device':{'category':'mobile'}}]
    assert len(datalayer_to_events(json.dumps(trace).encode())) == 1
    assert len(adapt_bigquery_json(json.dumps(bq).encode())) == 1
