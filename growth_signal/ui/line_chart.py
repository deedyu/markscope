"""Plotly 꺾은선의 기간 이동과 표시 범위별 Y축 조정을 제공한다."""
import base64
import json
import math
import re
import numpy as np
import pandas as pd
from functools import lru_cache
from html import escape
import plotly.graph_objects as go
import plotly.io as pio
from plotly.offline import get_plotlyjs
import streamlit as st

LINE_CHART_CONFIG = {
    'scrollZoom': True,
    'displayModeBar': True,
    'displaylogo': False,
    'responsive': True,
    'doubleClick': 'reset',
    'modeBarButtonsToRemove': ['lasso2d', 'select2d'],
}
INSTRUCTIONS = '스크롤: 확대·축소 / 드래그: 기간 이동 / 더블 클릭: 초기화'
# Streamlit이 네이티브 Plotly 차트에서 치환하는 테마 색상 토큰의 대체 팔레트다.
PALETTE = ('#2563eb', '#14b8a6', '#f59e0b', '#8b5cf6', '#ef4444', '#0ea5e9', '#84cc16', '#ec4899', '#64748b', '#a855f7')


@lru_cache(maxsize=1)
def _plotly_bundle() -> str:
    """설치된 Plotly JS를 재사용한다. 네트워크나 CDN을 사용하지 않는다."""
    return get_plotlyjs()


def configure_line_figure(fig: go.Figure, *, temporal: bool) -> go.Figure:
    """휠 확대와 드래그가 X축 중심으로 작동하도록 사본을 설정한다."""
    configured = go.Figure(fig)
    configured.update_layout(dragmode='pan', hovermode='closest', autosize=True)
    for trace in configured.data:
        if not hasattr(trace, 'line'): continue
        color = trace.line.color
        if isinstance(color, str) and re.fullmatch(r'#00000[1-9aA]', color):
            trace.line.color = PALETTE[(int(color[1:],16)-1) % len(PALETTE)]
    # Y축은 사용자가 조작하는 대신 표시된 X 범위의 값에 맞춰 조정한다.
    configured.update_yaxes(fixedrange=True, autorange=True)
    configured.update_xaxes(fixedrange=False)
    if temporal:
        configured.update_xaxes(rangeslider_visible=True)
    return configured


def set_analysis_date_range(fig: go.Figure, start, end) -> go.Figure:
    """그래프의 초기·재설정 X축을 선택된 날짜의 양끝으로 고정한다."""
    first = pd.Timestamp(start).normalize()
    last = pd.Timestamp(end).normalize() + pd.Timedelta(days=1) - pd.Timedelta(milliseconds=1)
    if first > last:
        raise ValueError('시작일은 종료일보다 늦을 수 없습니다.')
    result = go.Figure(fig)
    result.update_xaxes(range=[first.isoformat(), last.isoformat()], autorange=False)
    return result


def _plain_array(value):
    """Plotly 6의 바이너리 숫자 배열을 JS에서 순회 가능한 배열로 바꾼다."""
    if not isinstance(value, dict) or not {'dtype', 'bdata'} <= set(value):
        return value
    numbers = np.frombuffer(base64.b64decode(value['bdata']), dtype=np.dtype(value['dtype']))
    shape = value.get('shape')
    if shape:
        dimensions = tuple(int(part.strip()) for part in shape.split(',')) if isinstance(shape, str) else tuple(shape)
        numbers = numbers.reshape(dimensions)
    def clean(item):
        if isinstance(item, list): return [clean(element) for element in item]
        if isinstance(item, float) and not math.isfinite(item): return None
        return item
    return clean(numbers.tolist())


def _figure_payload(fig: go.Figure) -> str:
    """안전한 JSON을 만들고 가시 범위 계산에 필요한 숫자 배열을 복원한다."""
    result = json.loads(pio.to_json(fig))
    for trace in result.get('data', []):
        for field in ('x', 'y', 'customdata'):
            if field in trace: trace[field] = _plain_array(trace[field])
    return json.dumps(result, ensure_ascii=True, allow_nan=False).replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')


def line_chart_html(fig: go.Figure, *, temporal: bool, height: int = 440) -> str:
    """독립 Plotly 문서를 만든다. 입력 문자열은 스크립트 태그 밖으로 벗어나지 못한다."""
    configured = configure_line_figure(fig, temporal=temporal)
    # Plotly JSON 안의 사용자 입력이 HTML script를 닫지 않도록 이스케이프한다.
    payload = _figure_payload(configured)
    config = json.dumps(LINE_CHART_CONFIG, ensure_ascii=True)
    # x축 변경(휠·이동·슬라이더)에서 보이는 실제 점의 y 범위만 사용한다.
    script = r"""
    const graph = document.getElementById('chart');
    const figure = FIGURE_PAYLOAD;
    const config = CHART_CONFIG;
    const temporal = IS_TEMPORAL;
    const toX = (value) => {
      if (temporal) return new Date(value).getTime();
      if (typeof value === 'string' && value.trim() === '') return NaN;
      return Number(value);
    };
    function adjustY() {
      const xaxis = graph._fullLayout && graph._fullLayout.xaxis;
      if (!xaxis || !xaxis.range || xaxis.type === 'category') return;
      const lo = toX(xaxis.range[0]);
      const hi = toX(xaxis.range[1]);
      if (!Number.isFinite(lo) || !Number.isFinite(hi)) return;
      let minimum = Infinity, maximum = -Infinity;
      for (const trace of graph.data) {
        if (trace.visible === 'legendonly' || trace.visible === false || !trace.x || !trace.y) continue;
        for (let index = 0; index < Math.min(trace.x.length, trace.y.length); index++) {
          const x = toX(trace.x[index]);
          const raw = trace.y[index];
          if (raw === null || raw === undefined || raw === '') continue;
          const y = Number(raw);
          if (Number.isFinite(x) && Number.isFinite(y) && x >= Math.min(lo, hi) && x <= Math.max(lo, hi)) {
            minimum = Math.min(minimum, y); maximum = Math.max(maximum, y);
          }
        }
      }
      // 표시 구간에 점이 없으면 기존 축을 유지한다. 0과 결측값을 혼동하지 않는다.
      if (!Number.isFinite(minimum) || !Number.isFinite(maximum)) return;
      if (graph.layout.meta && Number.isFinite(graph.layout.meta.reference_index)) {
        minimum = Math.min(minimum, graph.layout.meta.reference_index);
        maximum = Math.max(maximum, graph.layout.meta.reference_index);
      }
      const padding = (maximum - minimum) * 0.08 || Math.abs(maximum) * 0.08 || 1;
      Plotly.relayout(graph, {'yaxis.range': [minimum - padding, maximum + padding]});
    }
    Plotly.newPlot(graph, figure.data, figure.layout, config).then(() => {
      graph.on('plotly_relayout', (event) => {
        if (event['xaxis.autorange'] === true) {
          Plotly.relayout(graph, {'yaxis.autorange': true});
        } else if (event['xaxis.range'] || event['xaxis.range[0]'] !== undefined || event['xaxis.range[1]'] !== undefined) {
          adjustY();
        }
      });
      graph.on('plotly_restyle', adjustY);
    });
    """.replace('CHART_CONFIG', config).replace('IS_TEMPORAL', 'true' if temporal else 'false').replace('FIGURE_PAYLOAD', payload)
    # 모든 출력은 동일 출처의 iframe 안에서 실행되며 입력은 JSON으로만 전달한다.
    title = escape(str(configured.layout.title.text or '꺾은선 그래프'))
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{title}</title>
    <style>html,body,#chart{{width:100%;height:100%;margin:0;background:transparent;overflow:hidden}}</style>
    <script>{_plotly_bundle()}</script></head><body><div id="chart"></div><script>{script}</script></body></html>"""


def show_line_chart(fig: go.Figure, *, temporal: bool, height: int | None = None) -> None:
    """공통 대화형 차트와 조작 안내를 표시한다."""
    chart_height = height or int(fig.layout.height or 440)
    st.iframe(line_chart_html(fig, temporal=temporal, height=chart_height), height=chart_height, alt='기간 확대와 이동이 가능한 꺾은선 그래프')
    st.caption(INSTRUCTIONS)
