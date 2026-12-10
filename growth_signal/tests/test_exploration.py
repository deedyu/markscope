"""집계 행과 실제 이벤트 수를 구분하고 필터·집계 결과를 검증한다."""
from datetime import date
import pandas as pd
from growth_signal.src.exploration import prepare, filter_data, aggregate, metrics


def test_aggregate_counts_and_grain_do_not_sum_users():
    raw=pd.DataFrame({'event_date':['20201101','20201102','20201201'], 'event_name':['purchase','purchase','purchase'], 'device_category':['mobile','desktop','mobile'], 'events':[4,8,10], 'users':[3,5,9]})
    original=raw.copy(deep=True); data=prepare(raw,'aggregate')
    assert metrics(data)['events']==22 and metrics(data)['rows']==3
    assert metrics(data)['purchase_per_session_start'] is None
    assert aggregate(data,'월별')['count'].tolist()==[12,10]
    assert 'users' not in aggregate(data,'월별')
    filtered=filter_data(data,date(2020,11,1),date(2020,11,30),['mobile'])
    assert filtered['count'].sum()==4 and raw.equals(original)


def test_raw_events_and_session_ratio():
    raw=pd.DataFrame({'event_date':['2026-01-01']*3,'event_name':['purchase','session_start','session_start']})
    data=prepare(raw,'event'); result=metrics(data)
    assert result['events']==3 and result['purchase_per_session_start']==.5
    assert aggregate(data,'주별')['count'].sum()==3


def test_ui_aggregate_filters_and_modes():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from growth_signal.src.data_loader import load_public_csv
    from growth_signal.src.monitoring import volume_anomalies
    fixture=Path(__file__).parent/'fixtures'/'public_daily_fixture.csv'
    frame,_=load_public_csv(fixture.read_bytes(),'일별 집계')
    app=AppTest.from_file(str(Path(__file__).parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['monitor']={'source':'테스트 fixture','kind':'aggregate','events':frame,'orders':None,'findings':None,'rules':None,'anomalies':volume_anomalies(frame,count_column='events'),'impact':None,'missing_columns':[]}
    app.run()
    assert not app.exception and any(x.label=='관측 이벤트 수' for x in app.metric)
    app.sidebar.radio[0].set_value('👥 고객 행동 분석').run()
    assert not app.exception
    assert {x.label for x in app.selectbox} >= {'집계 단위','차트 유형'}
    next(x for x in app.selectbox if x.label=='집계 단위').set_value('월별').run()
    next(x for x in app.selectbox if x.label=='차트 유형').set_value('막대').run()
    assert not app.exception
    app.sidebar.radio[0].set_value('🧪 고급 분석 및 실험').run()
    assert not app.exception
    app.sidebar.radio[0].set_value('📋 분석 보고서').run()
    assert not app.exception and app.get('download_button')


def test_filter_state_survives_menu_navigation():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from growth_signal.src.data_loader import load_public_csv
    from growth_signal.src.monitoring import volume_anomalies
    frame,_=load_public_csv((Path(__file__).parent/'fixtures'/'public_daily_fixture.csv').read_bytes(),'일별 집계')
    app=AppTest.from_file(str(Path(__file__).parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['monitor']={'source':'fixture','kind':'aggregate','events':frame,'orders':None,'findings':None,'rules':None,'anomalies':volume_anomalies(frame,count_column='events'),'impact':None,'missing_columns':[]}
    app.run()
    devices=next(x for x in app.multiselect if x.label=='기기')
    selected=devices.options[:1]; devices.set_value(selected).run()
    assert not app.exception
    app.sidebar.radio[0].set_value('🗂 데이터 관리').run()
    app.sidebar.radio[0].set_value('👥 고객 행동 분석').run()
    assert not app.exception and next(x for x in app.multiselect if x.label=='기기').value==selected


def test_missing_device_is_retained_in_default_selection():
    raw=pd.DataFrame({'event_date':['2020-11-01','2020-11-01'], 'event_name':['purchase','purchase'], 'device_category':['mobile',None], 'events':[4,8]})
    data=prepare(raw,'aggregate')
    selected=filter_data(data,date(2020,11,1),date(2020,11,1),['mobile','미상'])
    assert metrics(selected)['events']==12
    assert set(aggregate(selected,'일별',by_device=True)['device_category'])=={'mobile','미상'}
    assert pd.isna(raw.loc[1,'device_category'])
