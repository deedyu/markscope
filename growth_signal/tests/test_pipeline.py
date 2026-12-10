"""핵심 로컬 시뮬레이션 흐름과 경계 조건."""
import pytest
import pandas as pd
from pandas.testing import assert_frame_equal
from growth_signal.src.data_generator import SimulationConfig, generate_data
from growth_signal.src.fault_injector import FAULTS, inject_faults
from growth_signal.src.validator import validate
from growth_signal.src.impact_analyzer import analyze
from growth_signal.src.evaluation import evaluate
from growth_signal.src.health_score import score
from growth_signal.src.anomaly_detector import detect


def data():
    return generate_data(SimulationConfig(customers=50,days=10,seed=7,purchase_probability=1,cart_probability=1,checkout_probability=1))


def test_generation_reproducible_and_consistent():
    a=data(); b=data()
    for key in a: assert_frame_equal(a[key],b[key])
    result=validate(a['events'],a['orders'],a['products'])
    assert result.empty
    assert analyze(a['events'],a['orders'])['revenue_error']==0
    with pytest.raises(ValueError): generate_data(SimulationConfig(customers=0))


@pytest.mark.parametrize('fault', FAULTS)
def test_faults_separated(fault):
    a=data(); before=a['events'].copy(deep=True)
    damaged,manifest=inject_faults(a['events'],[fault],.5,seed=1)
    assert not manifest.empty
    assert_frame_equal(before,a['events'])
    assert set(manifest.fault_type)=={fault}
    if fault=='purchase_duplicate':
        assert all(manifest.affected_event_id.str.startswith('DUP-'))
    result=validate(damaged,a['orders'],a['products'])
    assert not result.empty


def test_combined_and_metrics():
    a=data(); damaged,manifest=inject_faults(a['events'],['purchase_missing','purchase_duplicate','value_error'],.2,seed=1)
    found=validate(damaged,a['orders'],a['products'])
    assert {'GS_ORDER_EVENT_MISSING','GS_TX_DUPLICATE','GS_VALUE'} <= set(found.rule_id)
    evaluation=evaluate(manifest,found,damaged,a['orders'])
    assert evaluation.loc[evaluation.fault_type.eq('purchase_missing'),'recall'].iloc[0] == 1
    assert 0 <= score(found,len(damaged),len(a['orders']))['score'] <= 100
    assert isinstance(detect(damaged,a['orders']),pd.DataFrame)


def test_empty():
    a=generate_data(SimulationConfig(customers=2,days=1,purchase_probability=0))
    assert analyze(a['events'],a['orders'])['revenue_error_rate'] is None
    assert validate(a['events'],None,None).status.eq('NOT_APPLICABLE').sum()==2
    assert detect(a['events'],a['orders']).empty


def test_streamlit_pipeline():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['_pending_page']='Fault Injection Lab'; app.run()
    app.number_input[0].set_value(20)
    app.button[0].click().run()
    assert not app.exception
    app.button[1].click().run()
    assert not app.exception
    app.session_state['_pending_page']='Event Inspector'; app.run()
    app.button[0].click().run()
    assert not app.exception
    for name in ['Overview','Data Explorer','Impact Analyzer','Incident Center','Test Results']:
        app.session_state['_pending_page']=name; app.run()
        assert not app.exception


def test_item_mutation_is_isolated():
    original=data()
    damaged, manifest=inject_faults(original['events'],['price_error'],1,1)
    purchase=manifest.iloc[0]
    unrelated=original['events'].query("event_name == 'view_item'").iloc[0]
    after=damaged[damaged.event_id.eq(unrelated.event_id)].iloc[0]
    assert after['items'] == unrelated['items']
    assert purchase.original_value['items'][0]['price'] != purchase.corrupted_value['items'][0]['price']


def test_experiment_and_breakdown():
    from growth_signal.src.experiment_simulator import simulate_ab
    from growth_signal.src.impact_analyzer import breakdown
    result=simulate_ab(1000,missing_b=1,seed=2)
    assert result.loc[1,'observed_purchases']==0
    a=data(); summary=breakdown(a['events'],a['orders'],'device_category')
    assert summary['difference'].sum()==0


def test_status_critical_and_session_collision():
    from growth_signal.src.validator import summarize_rules
    a=data(); damaged,manifest=inject_faults(a['events'],['purchase_missing'],.3,1)
    result=validate(damaged,a['orders'],a['products'])
    assert score(result,len(damaged),len(a['orders']))['critical']
    states=summarize_rules(result,damaged,a['orders'],a['products']).set_index('rule_id').status
    assert states['GS_ORDER_EVENT_MISSING']=='FAIL' and states['GS_TIME_ORDER']=='NOT_APPLICABLE'
    sample=a['events'].iloc[:2].copy(); sample['user_pseudo_id']=['x','y']; sample['session_id']='same'
    assert analyze(sample,a['orders'].iloc[:0])['sessions']==2


def test_ab_ui():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['_pending_page']='A/B Experiment Simulator'; app.run()
    app.button[0].click().run()
    assert not app.exception and len(app.dataframe)==1


def test_evaluation_missing_values_are_not_false_positives():
    a=data()
    for fault in ['transaction_missing','required_missing','identity_missing','acquisition_missing']:
        damaged,manifest=inject_faults(a['events'],[fault],.2,1)
        found=validate(damaged,a['orders'],a['products'])
        metrics=evaluate(manifest,found,damaged,a['orders']).set_index('fault_type').loc[fault]
        assert metrics['active'] == len(manifest)
        assert metrics['recall'] == 1 and metrics['FP'] == 0


def test_segmented_incident_and_insufficient_baseline():
    a=generate_data(SimulationConfig(customers=1000,days=10,seed=2,cart_probability=1,checkout_probability=1,purchase_probability=1))
    events=a['events']; day=events.event_date.max()
    damaged=events[~((events.event_date==day)&(events.device_category=='mobile')&(events.event_name=='purchase'))]
    incidents=detect(damaged,a['orders'])
    assert ((incidents.affected_date==day)&(incidents.affected_scope=='device_category=mobile')&(incidents.incident_type=='event_only_drop')).any()
    assert 'insufficient_baseline' in set(incidents.incident_type)


def test_multiple_faults_survive_and_are_evaluated():
    a=data()
    for faults in [['purchase_missing','purchase_duplicate'],['transaction_missing','value_error'],['price_error','currency_error'],['required_missing','identity_missing','acquisition_missing']]:
        damaged,manifest=inject_faults(a['events'],faults,.5,seed=7)
        result=validate(damaged,a['orders'],a['products'])
        metrics=evaluate(manifest,result,damaged,a['orders'])
        for fault in faults:
            row=metrics.set_index('fault_type').loc[fault]
            assert row['configured_injections'] > 0 and row['active']+row['inactive'] <= row['configured_injections']
            assert row['status']=='EVALUATED'


def test_scoped_outage_and_channel_outage():
    a=data()
    mobile,m1=inject_faults(a['events'],['collection_outage'],.5,seed=1,scope={'device_category':'mobile'})
    damaged,m2=inject_faults(mobile,['collection_outage'],.5,seed=2,scope={'source':'google'})
    assert not m1.empty and not m2.empty
    assert len(damaged)==len(a['events'])-len(m1)-len(m2)
    assert set(m1.affected_scope.map(lambda x:x['device_category']))=={'mobile'}
    assert evaluate(pd.concat([m1,m2]),validate(damaged,a['orders'],a['products']),damaged,a['orders']).set_index('fault_type').loc['collection_outage','status']=='NOT_EVALUABLE'


def test_overlapping_item_faults_remain_active():
    a=data(); damaged,manifest=inject_faults(a['events'],['price_error','quantity_error'],1,seed=4)
    evaluated=evaluate(manifest,validate(damaged,a['orders'],a['products']),damaged,a['orders']).set_index('fault_type')
    assert evaluated.loc['price_error','active']==len(a['orders'])
    assert evaluated.loc['quantity_error','active']==len(a['orders'])


def test_item_ledger_detects_compensating_price_changes():
    from copy import deepcopy
    a=data(); event=deepcopy(a['events'].to_dict('records'))
    purchase=next(row for row in event if row['event_name']=='purchase')
    purchase['items'][0]['price'] += 1000
    purchase['value'] += 1000 * purchase['items'][0]['quantity']
    frame=pd.DataFrame(event); frame['value']=pd.Series([r['value'] for r in event],dtype=object)
    found=validate(frame,a['orders'],a['products'],a['order_items'])
    assert any('주문 상세와' in evidence for evidence in found['evidence'])


def test_ui_injection_settings_clear_stale_results():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['_pending_page']='Fault Injection Lab'; app.run()
    app.number_input[0].set_value(20)
    app.button[0].click().run()
    app.button[1].click().run()
    assert 'corrupt' in app.session_state and 'manifest' in app.session_state
    app.slider[0].set_value(.3).run()
    assert 'corrupt' not in app.session_state and 'manifest' not in app.session_state


def test_bad_nested_identifier_does_not_crash():
    from copy import deepcopy
    a=data(); entries=deepcopy(a['events'].to_dict('records'))
    item_event=next(row for row in entries if row['items'])
    item_event['items'][0]['item_id']=['bad']
    event_frame=pd.DataFrame(entries)
    event_frame['value']=pd.Series([row['value'] for row in entries],dtype=object)
    assert 'GS_TYPE' in set(validate(event_frame,a['orders'],a['products']).rule_id)


def test_incident_distinguishes_ledger_and_measurement_changes():
    from copy import deepcopy
    rows=[]; orders=[]
    for day in range(1,5):
        for index in range(6):
            uid=f'U{day}-{index}'; session=f'S{day}-{index}'; tx=f'T{day}-{index}'
            orders.append({'transaction_id':tx,'user_id':uid,'session_id':session,'order_timestamp':f'2026-11-0{day}T12:00:00Z','order_value':100})
            rows.append({'event_id':f'E{day}-{index}','event_name':'purchase','event_date':f'2026-11-0{day}','user_pseudo_id':'anon-'+uid,'session_id':session,'source':'google','device_category':'mobile','transaction_id':tx,'value':100})
    e=pd.DataFrame(rows); o=pd.DataFrame(orders); last='2026-11-04'
    def kinds(ev,order):
        frame=detect(ev,order)
        return set(frame.loc[(frame.affected_date==last)&(frame.affected_scope=='전체'),'incident_type'])
    decrease=o[(o.order_timestamp.str[:10]!=last)|o.transaction_id.isin(['T4-0','T4-1'])]
    matched=e[(e.event_date!=last)|e.transaction_id.isin(['T4-0','T4-1'])]
    assert 'ledger_and_event_drop' in kinds(matched,decrease)
    lost=e[(e.event_date!=last)|e.transaction_id.isin(['T4-0'])]
    assert 'event_only_drop' in kinds(lost,o)
    assert 'combined_drop_with_gap' in kinds(lost,decrease)
    duplicated=pd.concat([e,pd.DataFrame([deepcopy(rows[-1])])],ignore_index=True)
    duplicated.loc[duplicated.index[-1],'event_id']='extra'
    assert 'duplicate_overcount' in kinds(duplicated,o)
