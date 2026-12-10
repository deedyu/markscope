"""주입 엔진과 독립적인 의사결정·공개 데이터 입력 회귀 테스트."""
from growth_signal.tests.ui_helpers import choose
import json
import pandas as pd
import pytest
from growth_signal.src.decision_support import capabilities, dependency_map, decision_gates, prioritize, incident_report
from growth_signal.src.public_data_adapter import adapt_bigquery_json
from growth_signal.src.experiment_simulator import assess_ab
from growth_signal.ui.monitor import build_report


def test_nested_export_mapping_and_input_preserved():
    raw = [{'event_name': 'purchase', 'event_timestamp': '1609459200000000', 'event_date': '20201231', 'user_pseudo_id': 'u',
            'event_params': [{'key': 'ga_session_id', 'value': {'int_value': '2'}}, {'key': 'currency', 'value': {'string_value': 'USD'}}, {'key': 'value', 'value': {'double_value': 12.5}}],
            'ecommerce': {'transaction_id': 't'}, 'items': [{'item_id': 'i', 'price': 12.5, 'quantity': 1}], 'device': {'category': 'mobile'}}]
    source=json.dumps(raw).encode(); events=adapt_bigquery_json(source)
    assert json.loads(source)==raw and len(events)==1
    assert events.iloc[0].event_date=='2021-01-01' and events.iloc[0].event_params['_export_event_date_property_timezone']=='20201231'
    assert events.iloc[0].session_id=='2' and events.iloc[0].value==12.5
    report=build_report(events,None,'BigQuery 중첩 JSON')
    assert not ((report['findings'].rule_id=='GS_CURRENCY') & (report['findings'].status=='FAIL')).any()
    assert report['impact'] is None


def test_missing_evidence_never_proceeds_and_purchase_not_ctr():
    events=pd.DataFrame({'event_name':['purchase'], 'user_pseudo_id':['u'], 'session_id':['s'], 'transaction_id':['t']})
    cap=capabilities(events,source='fixture')
    findings=pd.DataFrame([{'rule_id':'GS_TX_DUPLICATE','status':'FAIL','severity':'CRITICAL','event_id':'x','transaction_id':'t','evidence':'duplicate'}])
    gates=decision_gates(cap,findings)
    assert gates.loc[gates['업무'].str.contains('ROAS'),'상태'].iloc[0]=='NOT_EVALUABLE'
    assert 'PROCEED' not in set(gates['상태'])
    deps=dependency_map(findings).set_index('metric_id')
    assert deps.loc['ctr','related_findings']==[] and deps.loc['purchase_revenue','related_findings']==['GS_TX_DUPLICATE']
    priority=prioritize(findings)
    assert priority.iloc[0].priority=='P1'
    report=incident_report(priority.iloc[0].to_dict(),cap,deps.reset_index(),gates)
    assert report['재검증 결과']=='미실행' and '미확정' in report['원인 가설']


def test_aggregate_and_small_sample_are_not_evaluable():
    cap=capabilities(pd.DataFrame({'event_name':['purchase'],'events':[3]}),kind='aggregate')
    assert set(decision_gates(cap,None)['상태'])=={'NOT_EVALUABLE'}
    stats=assess_ab(pd.DataFrame({'users':[2,2], 'observed_purchases':[1,0]}),expected_a=.5)
    assert stats['p_value'] is None and stats['ci_95'] is None and stats['srm_p_value'] is None
    with pytest.raises(ValueError): adapt_bigquery_json(b'[]')


def test_srm_and_missing_expected_ratio():
    data=pd.DataFrame({'users':[100,150], 'observed_purchases':[10,30]})
    assert assess_ab(data)['srm_p_value'] is None
    result=assess_ab(data,expected_a=.5)
    assert result['srm_p_value'] < .01 and result['ci_95'] is not None


def test_new_workspace_pages_preserve_monitor_data():
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    app=AppTest.from_file(str(Path(__file__).parents[1]/'app.py'), default_timeout=30).run()
    assert not app.exception
    choose(app,'데이터 가져오기')
    next(button for button in app.button if button.label=='시연용 데이터 불러오기').click().run()
    assert not app.exception and 'monitor' in app.session_state
    for label in ['연결 및 분석 범위','데이터 품질 진단','이상 징후 및 원인','KPI 영향 분석','의사결정 안전장치','장애 대응 보고서']:
        choose(app,label)
        assert not app.exception, label
        assert 'monitor' in app.session_state


def test_missing_export_column_is_not_confirmed_collection_failure():
    from growth_signal.src.monitoring import load_event_csv
    events, missing=load_event_csv(b'event_name,event_date\npurchase,2020-11-01\n')
    report=build_report(events,None,'공개 GA4 이벤트 CSV',missing=missing)
    f=report['findings']
    assert not ((f.rule_id=='GS_TX_MISSING') & (f.status=='FAIL')).any()
    assert not ((f.rule_id=='GS_TIME') & (f.status=='FAIL')).any()


def test_independent_event_failure_can_produce_workspace_report():
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    from growth_signal.src.monitoring import load_event_csv
    events, missing=load_event_csv(b'event_name,event_timestamp,user_pseudo_id,session_id,transaction_id,currency,value,items,event_params\npurchase,2026-11-01T12:00:00Z,u,s,T1,KRW,100,[],{}\npurchase,2026-11-01T12:00:01Z,u,s,T1,KRW,100,[],{}\n')
    report=build_report(events,None,'독립 테스트 fixture',missing=missing)
    app=AppTest.from_file(str(Path(__file__).parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['monitor']=report
    choose(app,'장애 대응 보고서')
    assert not app.exception
    assert any('Incident Action Report' in x.value for x in app.markdown)
    assert app.get('download_button')


def test_external_ledger_discrepancy_is_review_until_definitions_are_known():
    from growth_signal.src.monitoring import load_event_csv, load_orders_csv
    events,missing=load_event_csv(b'event_name,event_timestamp,transaction_id,currency,value,items,event_params\npurchase,2026-11-01T12:00:00Z,T1,KRW,100,"[{""item_id"":""p"",""item_name"":""n"",""item_category"":""c"",""price"":100,""quantity"":1}]",{}\n')
    orders=load_orders_csv(b'transaction_id,user_id,session_id,order_timestamp,currency,order_value\nT1,u,s,2026-11-01T12:00:00Z,KRW,110\n')
    f=build_report(events,orders,'프로젝트 이벤트 CSV',missing=missing)['findings']
    assert set(f.loc[f.rule_id=='GS_VALUE','status'])=={'WARNING'}
