"""공통 Plotly 선 그래프의 설정과 사용자 입력 직렬화 회귀 테스트."""
import pandas as pd
import plotly.graph_objects as go
from growth_signal.ui.line_chart import LINE_CHART_CONFIG, configure_line_figure, line_chart_html


def test_line_chart_config_does_not_mutate_source():
    fig=go.Figure(go.Scatter(x=pd.date_range('2024-01-01',periods=3),y=[2,8,4],name='구매'))
    configured=configure_line_figure(fig,temporal=True)
    assert LINE_CHART_CONFIG['scrollZoom'] is True
    assert LINE_CHART_CONFIG['doubleClick']=='reset' and LINE_CHART_CONFIG['displayModeBar'] is True
    assert configured.layout.dragmode=='pan' and configured.layout.yaxis.fixedrange is True
    assert configured.layout.xaxis.rangeslider.visible is True
    assert fig.layout.xaxis.rangeslider.visible is None
    numeric=configure_line_figure(fig,temporal=False)
    assert numeric.layout.xaxis.rangeslider.visible is None


def test_html_contains_local_plotly_and_safe_input():
    fig=go.Figure(go.Scatter(x=['2024-01-01'],y=[10],name='</script><img src=x>'))
    html=line_chart_html(fig,temporal=True)
    assert '"scrollZoom": true' in html and "graph.on('plotly_relayout'" in html
    assert 'yaxis.range' in html and 'https://cdn.plot.ly/' not in html[:2000]
    assert '</script><img src=x>' not in html and r'\u003c/script\u003e' in html


def test_binary_plotly_arrays_and_streamlit_colors_are_preserved():
    import json
    import numpy as np
    from growth_signal.ui.line_chart import _figure_payload, PALETTE
    fig=go.Figure(go.Scatter(x=np.array([1,2,3],dtype=np.int16),y=np.array([2.,float('nan'),8.]),line={'color':'#000001'}))
    configured=configure_line_figure(fig,temporal=False)
    payload=json.loads(_figure_payload(configured))
    assert payload['data'][0]['x']==[1,2,3]
    assert payload['data'][0]['y']==[2.,None,8.]
    assert payload['data'][0]['line']['color']==PALETTE[0]
    assert fig.data[0].line.color=='#000001'


def test_normalized_hover_keeps_actual_event_count(monkeypatch):
    from growth_signal.ui import analytics
    captured=[]
    monkeypatch.setattr(analytics,'show_line_chart',lambda fig,**kwargs:captured.append((fig,kwargs)))
    data=pd.DataFrame({'period':pd.to_datetime(['2024-01-01','2024-01-02']), 'series':['구매','구매'], 'count':[100.,125.], '실제 발생량':[8,10]})
    analytics.plot(data,color='series',y_label='첫 관측값 = 100')
    fig,settings=captured[0]
    assert settings['temporal'] is True
    assert list(fig.data[0].customdata[:,0])==[8,10]
    assert '실제 발생량' in fig.data[0].hovertemplate and '%{x|%Y-%m-%d}' in fig.data[0].hovertemplate
