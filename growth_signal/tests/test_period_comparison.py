"""불완전한 기간과 정상화 기준의 경계 조건."""
import pandas as pd
from growth_signal.src.exploration import prepare, aggregate_periods, normalize_periods


def sample(start, end, *, devices=('desktop',), value=10):
    rows=[{'event_date':str(day.date()), 'event_name':'purchase', 'device_category':device, 'events':value}
          for day in pd.date_range(start,end) for device in devices]
    return prepare(pd.DataFrame(rows),'aggregate')


def test_weekly_partial_boundaries_and_first_full_reference():
    data=sample('2024-01-03','2024-01-21')
    result=aggregate_periods(data,'주별')
    assert result.observed_days.tolist()==[5,7,7]
    assert result.expected_days.tolist()==[7,7,7]
    assert result.is_complete.tolist()==[False,True,True]
    normalized,refs=normalize_periods(result,value_column='count',series_columns=['event_name'])
    assert refs.iloc[0]['period']==pd.Timestamp('2024-01-08') and refs.iloc[0]['count']==70
    assert normalized.normalized_index.tolist()==[50/70*100,100,100]


def test_monthly_leap_year_partial_and_average():
    data=sample('2024-01-15','2024-03-15')
    result=aggregate_periods(data,'월별')
    assert result.observed_days.tolist()==[17,29,15]
    assert result.expected_days.tolist()==[31,29,31]
    assert result.is_complete.tolist()==[False,True,False]
    normalized,refs=normalize_periods(result,value_column='daily_average',series_columns=['event_name'])
    assert normalized.normalized_index.tolist()==[100,100,100]
    assert refs.iloc[0]['period']==pd.Timestamp('2024-02-01') and refs.iloc[0]['daily_average']==10


def test_missing_device_day_and_missing_values_never_count_as_zero():
    data=sample('2024-01-01','2024-01-07',devices=('desktop','mobile'))
    data=data[~((data.date==pd.Timestamp('2024-01-02')) & (data.device_category=='mobile'))].copy()
    data.loc[(data.date==pd.Timestamp('2024-01-03')) & (data.device_category=='mobile'),'count']=float('nan')
    row=aggregate_periods(data,'주별',expected_devices=['desktop','mobile']).iloc[0]
    assert row.observed_days==7 and row.valid_days==5 and not row.is_complete
    assert row['count']==120 and row['valid_count']==100 and row['daily_average']==20
    by_device=aggregate_periods(data,'주별',by_device=True).set_index('device_category')
    assert by_device.loc['desktop','is_complete'] and not by_device.loc['mobile','is_complete']


def test_missing_or_zero_first_full_period_does_not_create_a_baseline():
    partial=aggregate_periods(sample('2024-01-03','2024-01-05'),'주별')
    result,refs=normalize_periods(partial,value_column='count',series_columns=['event_name'])
    assert result.normalized_index.isna().all() and refs.iloc[0]['reason']=='완전한 기준 기간 없음'
    data=sample('2024-01-01','2024-01-14'); data.loc[data.date<pd.Timestamp('2024-01-08'),'count']=0
    result,refs=normalize_periods(aggregate_periods(data,'주별'),value_column='count',series_columns=['event_name'])
    assert result.normalized_index.isna().all() and refs.iloc[0]['reason']=='기준값이 0 또는 결측'


def test_series_choose_independent_full_periods():
    data=sample('2024-01-01','2024-01-21',devices=('desktop','mobile'))
    data=data[~((data.device_category=='mobile') & (data.date<pd.Timestamp('2024-01-08')))]
    grouped=aggregate_periods(data,'주별',by_device=True)
    out, refs=normalize_periods(grouped,value_column='count',series_columns=['event_name','device_category'])
    refs=refs.set_index('device_category')
    assert refs.loc['desktop','period']==pd.Timestamp('2024-01-01')
    assert refs.loc['mobile','period']==pd.Timestamp('2024-01-08')
    assert out.normalized_index.notna().all()


def test_analysis_range_and_reference_line_are_explicit(monkeypatch):
    from datetime import date
    from growth_signal.ui import analytics
    captured=[]
    monkeypatch.setattr(analytics,'show_line_chart',lambda fig,**kwargs:captured.append((fig,kwargs)))
    frame=pd.DataFrame({'plot_period':pd.to_datetime(['2024-01-03','2024-01-08']), 'series':['구매','구매'],
                        'count':[70.,100.], '실제 발생량':[50,70], '관측 일수':[5,7], '전체 일수':[7,7]})
    analytics.plot(frame,x='plot_period',color='series',y_label='정규화 지수',date_bounds=(date(2024,1,3),date(2024,1,21)),reference_line=True)
    fig,settings=captured[0]
    assert list(fig.layout.xaxis.range)==['2024-01-03T00:00:00','2024-01-21T23:59:59.999000']
    assert fig.layout.xaxis.autorange is False and settings['temporal']
    assert fig.layout.shapes[0].y0==100 and fig.layout.shapes[0].line.dash=='dot'
    assert '실제 발생량' in fig.data[0].hovertemplate and '정규화 지수' in fig.data[0].hovertemplate
    assert '관측 일수' in fig.data[0].hovertemplate


def test_ui_period_options_and_actual_reference():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from growth_signal.src.monitoring import volume_anomalies
    frame=sample('2024-01-15','2024-03-15').drop(columns=['date','count'])
    app=AppTest.from_file(str(Path(__file__).parents[1]/'app.py'),default_timeout=30).run()
    app.session_state['monitor']={'source':'독립 fixture','kind':'aggregate','events':frame,'orders':None,'findings':None,'rules':None,'anomalies':volume_anomalies(frame,count_column='events'),'impact':None,'missing_columns':[]}
    app.run(); app.sidebar.radio[0].set_value('👥 고객 행동 분석').run()
    next(x for x in app.selectbox if x.label=='집계 단위').set_value('월별').run()
    next(x for x in app.checkbox if x.label=='첫 완전 기간을 100으로 맞춰 비교').check().run()
    assert not app.exception
    refs=next(df.value for df in app.dataframe if '기준 실제 발생량' in df.value.columns)
    assert refs.iloc[0]['기준 실제 발생량']==290 and refs.iloc[0]['기준 비교값']==290
    next(x for x in app.radio if x.label=='불완전한 기간 처리').set_value('관측 일평균으로 비교').run()
    assert not app.exception and app.warning
    refs=next(df.value for df in app.dataframe if '기준 실제 발생량' in df.value.columns)
    assert refs.iloc[0]['기준 실제 발생량']==290 and refs.iloc[0]['기준 비교값']==10
    assert any('관측 일수' in df.value.columns and list(df.value['관측 일수'])==[17,29,15] for df in app.dataframe)
