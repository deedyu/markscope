"""업로드 중심 모니터링과 원장 없는 판단 범위 검증."""
from growth_signal.tests.ui_helpers import choose
from pathlib import Path
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from growth_signal.src.monitoring import load_event_csv,load_orders_csv,inspect_data,volume_anomalies
from growth_signal.ui.monitor import build_report

ROOT=Path(__file__).resolve().parents[1]


def test_import_auto_checks_without_ledger():
    content=b'event_date,event_name,user_pseudo_id\n20201101,page_view,a\n20201102,purchase,b\n'
    events,missing=load_event_csv(content)
    report=build_report(events,None,'공개 GA4 이벤트 CSV',missing=missing)
    assert report['impact'] is None and report['orders'] is None
    assert report['rules'].set_index('rule_id').loc['GS_ORDER_EVENT_MISSING','status']=='NOT_APPLICABLE'
    assert 'event_timestamp' in missing and 'event_id' in missing
    assert not report['findings'].empty
    assert not any(report['findings'].rule_id.eq('GS_ORDER_EVENT_MISSING') & report['findings'].status.eq('FAIL'))


def test_unknown_event_volume_change_uses_only_past():
    data=pd.DataFrame({'event_name':['unexpected_action']*5,'event_date':['2020-11-01','2020-11-02','2020-11-03','2020-11-04','2020-11-05'],'events':[10,10,10,30,500]})
    anomalies=volume_anomalies(data,count_column='events')
    first=anomalies[anomalies.date.eq('2020-11-04')].iloc[0]
    assert first.event_name=='unexpected_action' and first.baseline==10 and first.observed==30
    assert first.classification=='관측된 이상 신호' and '가능성' in first.hypothesis
    assert volume_anomalies(data.iloc[:3],count_column='events').empty


def test_internal_import_parses_items_and_ledger():
    payload=b'event_name,event_timestamp,transaction_id,currency,value,items,event_params\npurchase,2026-11-01T12:00:00Z,T1,KRW,100,"[{""item_id"":""P1"",""item_name"":""Item"",""item_category"":""A"",""price"":100,""quantity"":1}]",{}\n'
    orders=b'transaction_id,user_id,session_id,order_timestamp,currency,order_value\nT1,U1,S1,2026-11-01T12:00:00Z,KRW,100\n'
    events,missing=load_event_csv(payload); ledger=load_orders_csv(orders)
    report=inspect_data(events,ledger)
    assert events.iloc[0].event_date=='2026-11-01' and isinstance(events.iloc[0]['items'],list)
    assert report['impact']['revenue_error']==0 and 'event_id' in missing
    with pytest.raises(ValueError): load_orders_csv(orders.replace(b'KRW',b'USD'))


def test_dashboard_demo_runs_automatically_and_is_separate_from_lab():
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    assert app.session_state['legacy_menu']=='Dashboard' and 'monitor' not in app.session_state
    assert app.sidebar.radio and not any('이전 화면 바로가기' in str(x.label) for x in app.expander)
    next(b for b in app.button if '데이터 가져오기' in b.label).click().run()
    next(b for b in app.button if b.label=='시연용 데이터 불러오기').click().run()
    assert not app.exception and app.session_state['legacy_menu']=='Dashboard'
    report=app.session_state['monitor']
    assert report['source']=='시연용 가상 데이터' and report['orders'] is not None
    assert report['findings'].empty and 'manifest' not in app.session_state
    assert report['segment_incidents'] is not None


def test_aggregate_is_not_misread_as_raw():
    with pytest.raises(ValueError,match='집계'):
        load_event_csv((ROOT/'tests/fixtures/public_daily_fixture.csv').read_bytes())


def test_purchase_without_items_is_not_a_confirmed_amount_mismatch():
    events,_=load_event_csv(b'event_date,event_name,value,currency\n2020-11-01,purchase,100,KRW\n')
    report=inspect_data(events)
    value=report['findings'][report['findings'].rule_id.eq('GS_VALUE')]
    assert not value.empty and set(value.status)=={'NOT_APPLICABLE'}
    assert report['impact'] is None


def test_demo_monitor_isolated_from_research_lab():
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    choose(app,'데이터 가져오기')
    next(b for b in app.button if b.label=='시연용 데이터 불러오기').click().run()
    before=app.session_state['monitor']['events'].copy(deep=True)
    choose(app,'실험 시나리오')
    next(b for b in app.button if b.label=='빠른 분석 시작').click().run()
    assert not app.exception and 'manifest' in app.session_state
    assert app.session_state['monitor']['events'].equals(before)
    choose(app,'통합 대시보드')
    assert not app.exception and app.session_state['monitor']['source']=='시연용 가상 데이터'


def test_technical_documents_and_sample_remain_in_primary_navigation():
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    choose(app,'기술 문서')
    assert not app.exception and len(app.tabs)>=4
    choose(app,'데이터 관리')
    source=next(r for r in app.radio if r.label=='데이터 출처')
    source.set_value('기본 샘플 데이터').run()
    assert not app.exception and len(app.dataframe)==1


def test_incomplete_currency_suppresses_impact_calculation():
    events,_=load_event_csv(b'event_date,event_name,transaction_id,value,currency\n2020-11-01,purchase,T1,100,USD\n')
    orders=load_orders_csv(b'transaction_id,user_id,session_id,order_timestamp,currency,order_value\nT1,U1,S1,2020-11-01T12:00:00Z,KRW,100\n')
    assert inspect_data(events,orders)['impact'] is None
