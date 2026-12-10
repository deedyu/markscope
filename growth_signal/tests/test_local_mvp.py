"""기간, 외부 형식 및 재평가의 로컬 경계 검증."""
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from growth_signal.src.data_loader import filter_period, load_public_csv, datalayer_to_events
from growth_signal.src.validator import validate, summarize_rules
from growth_signal.src.data_generator import SimulationConfig, generate_data
from growth_signal.src.fault_injector import inject_faults
from growth_signal.src.evaluation import evaluate, FAULT_RULE

FIX=Path(__file__).parent/'fixtures'


def test_period_inclusive_utc_boundaries():
    events=pd.DataFrame({'event_timestamp':['2026-11-01T00:00:00Z','2026-11-01T23:59:59Z','2026-11-02T00:00:00Z','bad',None], 'event_date':['2026-11-01','2026-11-01','2026-11-02','2026-11-01',None]})
    selected,unknown=filter_period(events,'event_timestamp',date(2026,11,1),date(2026,11,1),'event_date')
    assert list(selected.index)==[0,1,3] and unknown==1
    orders=pd.DataFrame({'order_timestamp':['2026-11-01T23:59:59Z','2026-11-02T00:00:00Z']})
    assert len(filter_period(orders,'order_timestamp',date(2026,11,1),date(2026,11,1))[0])==1
    with pytest.raises(ValueError): filter_period(events,'event_timestamp',date(2026,11,2),date(2026,11,1))


def test_public_csv_contracts_and_no_ledger():
    data,summary=load_public_csv((FIX/'public_daily_fixture.csv').read_bytes(),'일별 집계')
    assert len(data)==2 and summary['원장 대조']=='판단 불가' and '관측 사용자' not in summary
    raw,summary=load_public_csv(b'event_date,event_name,user_pseudo_id\n20201101,page_view,a\n20201101,purchase,a\n','원시 이벤트')
    assert summary['관측 사용자']==1 and len(raw)==2
    for content in [b'',b'event_date\n20201101\n',b'event_name,events,users\nx,bad,2\n']:
        with pytest.raises(ValueError): load_public_csv(content,'이벤트별 집계')
    with pytest.raises(ValueError): load_public_csv(b'event_name,events,users\n','이벤트별 집계')


def test_datalayer_import_and_unavailable_fields():
    events=datalayer_to_events((FIX/'datalayer_fixture.json').read_bytes())
    assert list(events.event_name)==['view_item','purchase'] and events.iloc[0].event_timestamp=='2026-11-01T23:59:59Z'
    assert events.iloc[1].transaction_id=='fixture-T1' and events.user_pseudo_id.isna().all()
    found=validate(events); statuses=summarize_rules(found,events).set_index('rule_id').status
    assert statuses['GS_ORDER_EVENT_MISSING']=='NOT_APPLICABLE' and statuses['GS_UNKNOWN_ORDER']=='NOT_APPLICABLE'
    assert 'GS_REQUIRED' in set(found.rule_id)
    with pytest.raises(ValueError): datalayer_to_events(b'{}')
    with pytest.raises(ValueError): datalayer_to_events(b'not-json')


def test_missing_and_numpy_scalar_types():
    events=datalayer_to_events((FIX/'datalayer_fixture.json').read_bytes())
    events.at[1,'value']=np.int64(89000); events.at[1,'currency']=pd.NA; events.at[0,'source']=np.nan
    found=validate(events)
    assert 'GS_CURRENCY' in set(found.rule_id) and 'GS_ACQUISITION' in set(found.rule_id)
    assert not any((found.rule_id=='GS_TYPE') & (found.evidence=='value'))


@pytest.mark.parametrize('seed',[42,73])
def test_single_fault_evaluation_reproduces(seed):
    data=generate_data(SimulationConfig(customers=150,seed=seed))
    for fault in FAULT_RULE:
        damaged,manifest=inject_faults(data['events'],[fault],.2,seed)
        results=validate(damaged,data['orders'],data['products'])
        row=evaluate(manifest,results,damaged,data['orders']).set_index('fault_type').loc[fault]
        if fault=='collection_outage': assert row['status']=='NOT_EVALUABLE'
        else: assert row['recall']==1 and row['precision']==1


def test_hidden_and_deleted_faults_recorded_separately():
    data=generate_data(SimulationConfig(customers=100,seed=2,cart_probability=1,checkout_probability=1,purchase_probability=1))
    changed,m1=inject_faults(data['events'],['transaction_missing'],1,seed=3)
    changed,m2=inject_faults(changed,['purchase_missing'],1,seed=4)
    manifest=pd.concat([m1,m2],ignore_index=True)
    result=evaluate(manifest,validate(changed,data['orders'],data['products']),changed,data['orders']).set_index('fault_type')
    assert result.loc['transaction_missing','inactive']==len(m1) and result.loc['purchase_missing','active']==len(m2)


def test_missing_purchase_lineage_does_not_create_null_transaction_truth():
    data=generate_data(SimulationConfig(customers=80,seed=8,cart_probability=1,checkout_probability=1,purchase_probability=1))
    step,first=inject_faults(data['events'],['transaction_missing'],1,1)
    damaged,second=inject_faults(step,['purchase_missing'],1,1)
    results=validate(damaged,data['orders'],data['products'])
    row=evaluate(pd.concat([first,second]),results,damaged,data['orders']).set_index('fault_type').loc['purchase_missing']
    assert row['TP']==len(data['orders']) and row['FN']==0 and row['FP']==0 and row['unresolved']==0
    unknown=evaluate(second,results,damaged,data['orders']).set_index('fault_type').loc['purchase_missing']
    assert unknown['status']=='PARTIALLY_EVALUABLE' and unknown['unresolved']==len(second)
    assert pd.isna(unknown['FP']) and pd.isna(unknown['precision'])


def test_period_change_clears_stale_validation():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['_pending_page']='Fault Injection Lab'; app.run()
    app.number_input[0].set_value(30); app.button[0].click().run()
    app.session_state['_pending_page']='Event Inspector'; app.run()
    app.button[0].click().run()
    assert 'results' in app.session_state
    app.sidebar.date_input[0].set_value((date(2026,11,1),date(2026,11,2))).run()
    assert not app.exception and 'results' not in app.session_state
    app.session_state['_pending_page']='Overview'; app.run()
    assert not app.exception


def test_all_sql_csv_schema_contracts():
    from growth_signal.src.data_loader import CSV_SCHEMAS
    for kind, columns in CSV_SCHEMAS.items():
        row={key:'1' for key in columns}
        content=(pd.DataFrame([row]).to_csv(index=False)).encode()
        frame,summary=load_public_csv(content,kind)
        assert len(frame)==1 and summary['원장 대조']=='판단 불가'
    with pytest.raises(ValueError): load_public_csv(b'event_name,events,users\nx,inf,1\n','이벤트별 집계')


def test_datalayer_handles_non_scalar_timestamp():
    events=datalayer_to_events(b'[{"event":"view_item","event_timestamp":[1],"ecommerce":{"items":[]}}]')
    assert events.iloc[0].event_timestamp is None
