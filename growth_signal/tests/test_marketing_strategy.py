"""독립 합성 집계로 마케팅 관측과 미실행 제안의 연결을 검사한다."""
import pandas as pd
from growth_signal.src.exploration import prepare
from growth_signal.src.marketing_strategy import analyze_marketing
from growth_signal.ui.marketing import render_report


def dataset() -> pd.DataFrame:
    rows=[]
    for i,day in enumerate(pd.date_range('2024-01-01',periods=28)):
        for device in ['desktop','mobile']:
            weekend=day.day_of_week>=5
            session=(50 if weekend else 100) if device=='desktop' else (25 if weekend else 50)
            purchase=(20 if i<14 else 10) if device=='desktop' else (4 if i<14 else 2)
            promo=10 if i<14 else 20
            for name,value in [('session_start',session),('purchase',purchase),('view_promotion',promo),('select_promotion',promo),('view_item',50)]:
                rows.append({'event_date':day.strftime('%Y-%m-%d'),'event_name':name,'device_category':device,'events':value,'users':1})
    return pd.DataFrame(rows)


def test_four_cases_observation_and_no_fabricated_experiment_result():
    f=prepare(dataset(),'aggregate'); cases={x['id']:x for x in analyze_marketing(f)}
    assert all(cases[k]['status']=='관측됨' for k in 'ABCD')
    assert '2024-01-01부터 2024-01-14까지' in cases['A']['confirmed_facts']
    assert '전환율이 아닙니다' in cases['D']['confirmed_facts']
    assert all(c['experiment_status']=='미실행' and not c['chart'].empty for c in cases.values())
    assert '식별할 수 없습니다' in cases['B']['target_candidate']
    report=render_report('가상 fixture',f,list(cases.values()))
    assert 'MARKSCOPE' in report and '미실행' in report and '가상 fixture' in report and '█' in report
    assert '성과 개선을 달성' not in report


def test_missing_dates_and_small_sample_are_not_a_false_problem():
    raw=dataset(); raw=raw[~((raw.event_date=='2024-01-03') & (raw.event_name=='purchase'))]
    cases={x['id']:x for x in analyze_marketing(prepare(raw,'aggregate'))}
    assert cases['A']['status']=='판단 불가' and cases['B']['status']=='판단 불가'
    assert cases['D']['status']=='판단 불가'
    short=prepare(dataset()[dataset().event_date<'2024-01-05'],'aggregate')
    cases={x['id']:x for x in analyze_marketing(short)}
    assert all(cases[x]['status']=='판단 불가' for x in 'ABC')


def test_missing_event_values_and_zero_denominator_are_not_validated_as_zero():
    raw=dataset(); raw.loc[(raw.event_name=='session_start') & (raw.event_date=='2024-01-01'),'events']=None
    cases={x['id']:x for x in analyze_marketing(prepare(raw,'aggregate'))}
    assert cases['A']['status']=='판단 불가' and cases['C']['status']=='판단 불가' and cases['D']['status']=='판단 불가'


def test_marketing_ui_uses_observed_case_and_keeps_advanced_tools():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from growth_signal.src.monitoring import volume_anomalies
    frame=dataset(); app=AppTest.from_file(str(Path(__file__).parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['monitor']={'source':'독립 가상 fixture','kind':'aggregate','events':frame,'orders':None,'findings':None,'rules':None,'anomalies':volume_anomalies(frame,count_column='events'),'impact':None,'missing_columns':[]}
    app.run()
    app.sidebar.radio[0].set_value('🔎 성과 진단').run()
    assert not app.exception and any('관측된 사실' in item.value for item in app.markdown)
    app.sidebar.radio[0].set_value('💡 마케팅 전략').run()
    assert not app.exception and any('실험 미실행' in item.value for item in app.caption)
    assert any('추가로 필요한 데이터' in item.value for item in app.markdown)
    app.sidebar.radio[0].set_value('📋 분석 보고서').run()
    assert not app.exception and app.get('download_button')
    assert any('MARKSCOPE 마케팅 분석 보고서' in item.value for item in app.markdown)
    app.sidebar.radio[0].set_value('🧪 고급 분석 및 실험').run()
    assert not app.exception and '오류 시뮬레이션' in app.sidebar.selectbox[0].options


def test_local_user_provided_public_csv_if_available():
    from pathlib import Path
    import pytest
    path=Path(__file__).parents[1]/'data/public/ga4_daily_events_92days.csv'
    if not path.exists(): pytest.skip('사용자가 제공한 집계 CSV가 로컬에 없습니다.')
    frame=pd.read_csv(path,dtype={'event_date':str})
    data=prepare(frame,'aggregate')
    assert len(data)==4143 and data['count'].sum()==4295584
    assert data.loc[data.event_name.eq('session_start'),'count'].sum()==354970
    assert data.loc[data.event_name.eq('purchase'),'count'].sum()==5692
    cases={c['id']:c for c in analyze_marketing(data)}
    assert cases['A']['status']=='관측됨' and '187,197→167,773' in cases['A']['confirmed_facts']
    assert cases['B']['status']=='기준 미충족' and cases['C']['status']=='관측됨'
    assert cases['D']['status']=='기준 미충족'


def test_changed_dataset_does_not_reuse_previous_strategy():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from growth_signal.src.monitoring import volume_anomalies
    full=dataset(); small=full[full.event_date<'2024-01-05'].copy()
    def report(frame,source):
        return {'source':source,'kind':'aggregate','events':frame,'orders':None,'findings':None,'rules':None,'anomalies':volume_anomalies(frame,count_column='events'),'impact':None,'missing_columns':[]}
    app=AppTest.from_file(str(Path(__file__).parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['monitor']=report(full,'충분한 가상 데이터'); app.run()
    app.sidebar.radio[0].set_value('💡 마케팅 전략').run()
    assert not app.exception and any('관측된 사실' in item.value for item in app.markdown)
    app.session_state['monitor']=report(small,'짧은 가상 데이터'); app.run()
    assert not app.exception
    assert any('전략을 연결할' in item.value for item in app.info)
    assert not any('2024-01-01부터 2024-01-14까지' in item.value for item in app.markdown)
