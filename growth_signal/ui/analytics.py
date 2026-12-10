"""사용자의 필터에 따라 실제 집계를 그리는 분석 화면."""
from datetime import timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from growth_signal.src.exploration import LABELS, prepare, filter_data, aggregate, aggregate_periods, normalize_periods, metrics
from growth_signal.src.monitoring import volume_anomalies
from growth_signal.src.marketing_strategy import analyze_marketing
from growth_signal.ui.navigation import navigate
from growth_signal.ui.line_chart import show_line_chart, set_analysis_date_range


def active_data():
    """현재 데이터와 공통 기간·기기 필터를 반환한다."""
    report=st.session_state.get('monitor')
    if report is None:
        st.info('분석할 데이터가 없습니다. 파일을 가져오거나 시연용 데이터를 선택하세요.')
        st.button('데이터 가져오기',on_click=navigate,args=('Import',),key='need_data')
        return None,None
    data=prepare(report['events'],report['kind']); dates=data.date.dropna()
    if dates.empty:
        st.warning('해석할 수 있는 날짜가 없습니다. event_date 형식을 확인하세요.'); return report,None
    if data.date.isna().any():
        st.warning(f"날짜를 해석할 수 없는 입력 행 {data.date.isna().sum():,}개는 기간 분석에서 제외합니다.")
    token=st.session_state.get('monitor_upload_token') or (report.get('source','demo'),st.session_state.get('monitor_upload_generation',0))
    if st.session_state.get('_filter_source') != token:
        for key in ('analysis_period','analysis_devices','saved_analysis_period','saved_analysis_devices'): st.session_state.pop(key,None)
        st.session_state['_filter_source']=token
    st.caption(f"데이터 출처: {report['source']} · {'일별 집계' if report['kind']=='aggregate' else '이벤트 원시 로그'}")
    bounds=(dates.min().date(),dates.max().date())
    saved=st.session_state.get('saved_analysis_period',bounds)
    if len(saved)!=2 or saved[0]<bounds[0] or saved[1]>bounds[1]: saved=bounds
    a,b=st.columns([2,1]); datesel=a.date_input('분석 기간',value=saved,min_value=bounds[0],max_value=bounds[1],key='analysis_period')
    devices=sorted(data.device_category.fillna('미상').astype(str).unique()) if 'device_category' in data else []
    saved_devices=st.session_state.get('saved_analysis_devices',devices)
    selected=b.multiselect('기기',devices,default=[d for d in saved_devices if d in devices],key='analysis_devices') if devices else None
    st.session_state['saved_analysis_period']=datesel
    st.session_state['saved_analysis_devices']=selected if selected is not None else []
    if len(datesel)!=2: st.info('시작일과 종료일을 선택하세요.'); return report,None
    filtered=filter_data(data,datesel[0],datesel[1],selected)
    if filtered.empty: st.warning('선택한 기간과 기기에 데이터가 없습니다. 필터를 변경해 주세요.')
    elif filtered['count'].isna().any(): st.warning(f"이벤트 수가 결측인 집계 행 {filtered['count'].isna().sum():,}개는 합계에서 제외됩니다. 전체 수로 해석하지 마세요.")
    st.caption('집계 행의 사용자 수는 중복될 수 있어 더하지 않습니다. 구매 이벤트/세션 시작 비율은 고유 세션 전환율이 아닙니다.')
    return report,filtered


def plot(frame, x='period', chart='꺾은선', color='event_name', y='count', y_label='이벤트 수', *, date_bounds=None, reference_line=False):
    """선택한 집계값과 실제 관측량을 표시한다."""
    frame=frame.copy()
    if color=='event_name': frame[color]=frame[color].map(lambda value:LABELS.get(value,value))
    labels={x:'기간','period':'기간','count':y_label,'event_name':'이벤트','device_category':'기기', y:y_label}
    custom=[column for column in ['실제 발생량','관측 일수','비교 가능 일수','전체 일수'] if column in frame]
    if chart=='막대': fig=px.bar(frame,x=x,y=y,color=color,barmode='group',labels=labels,custom_data=custom or None)
    elif chart=='누적 막대': fig=px.bar(frame,x=x,y=y,color=color,barmode='stack',labels=labels,custom_data=custom or None)
    elif chart=='영역': fig=px.area(frame,x=x,y=y,color=color,labels=labels,custom_data=custom or None)
    elif chart=='도넛': fig=px.pie(frame,names=color,values=y,hole=.45,labels=labels)
    else: fig=px.line(frame,x=x,y=y,color=color,markers=True,labels=labels,custom_data=custom or None)
    temporal=pd.api.types.is_datetime64_any_dtype(frame[x])
    if chart in ('꺾은선','막대','누적 막대','영역'):
        xfield='%{x|%Y-%m-%d}' if temporal else '%{x}'
        x_label='날짜' if temporal else '집계 구간'
        hover=f'<b>%{{fullData.name}}</b><br>{x_label}: {xfield}'
        if '실제 발생량' in custom:
            hover+=f"<br>실제 발생량: %{{customdata[{custom.index('실제 발생량')}]:,.0f}}건"
        if '관측 일수' in custom:
            hover+=f"<br>관측 일수: %{{customdata[{custom.index('관측 일수')}]}}일"
        if '비교 가능 일수' in custom:
            hover+=f"<br>비교 가능 일수: %{{customdata[{custom.index('비교 가능 일수')}]}}일"
        if '전체 일수' in custom:
            hover+=f" / %{{customdata[{custom.index('전체 일수')}]}}일"
        hover+=f'<br>{y_label}: %{{y:,.2f}}<extra></extra>'
        fig.update_traces(hovertemplate=hover)
    fig.update_layout(template='plotly_white',margin=dict(l=10,r=10,t=30,b=10),legend_title_text='')
    if not temporal and chart!='도넛': fig.update_xaxes(type='category')
    if reference_line and chart!='도넛':
        fig.add_hline(y=100,line_dash='dot',line_color='#64748b',annotation_text='기준 지수 100')
        fig.update_layout(meta={'reference_index':100})
    if temporal and date_bounds and len(date_bounds)==2:
        fig=set_analysis_date_range(fig,*date_bounds)
    if chart=='꺾은선': show_line_chart(fig,temporal=temporal)
    else: st.plotly_chart(fig,width='stretch')


def home() -> None:
    st.header('성과 개요')
    st.caption('고객 행동을 읽고, 마케팅의 다음 방향을 설계하다.')
    report,data=active_data()
    if data is None or data.empty: return
    m=metrics(data); c=st.columns(4)
    c[0].metric('관측 이벤트 수',f"{m['events']:,.0f}" if pd.notna(m['events']) else '평가 불가',help='집계 데이터는 events 열을 합하고 원시 이벤트는 행을 셉니다.')
    c[1].metric('세션 시작',f"{m['session_start']:,.0f}" if pd.notna(m['session_start']) else '평가 불가')
    c[2].metric('구매 이벤트',f"{m['purchase']:,.0f}" if pd.notna(m['purchase']) else '평가 불가')
    c[3].metric('구매 / 세션 시작',f"{m['purchase_per_session_start']:.2%}" if m['purchase_per_session_start'] is not None else '평가 불가',help='구매 이벤트 건수 / 세션 시작 이벤트 건수. 고유 세션 전환율이 아닙니다.')
    st.caption(f"선택된 입력 행 {m['rows']:,}개 · 집계 행 수와 이벤트 수는 다릅니다.")
    preferred=[x for x in ['session_start','view_item','add_to_cart','purchase'] if x in data.event_name.values]
    if preferred:
        st.subheader('주요 고객 행동 추이'); plot(aggregate(data[data.event_name.isin(preferred)],'일별'),date_bounds=st.session_state.get('analysis_period'))
    col1,col2=st.columns(2)
    with col1:
        st.subheader('월별 구매 이벤트')
        purchase=aggregate(data[data.event_name.eq('purchase')],'월별')
        if not purchase.empty:
            purchase['period']=purchase['period'].dt.strftime('%Y-%m')
            plot(purchase,chart='막대')
        else: st.info('선택 범위에 구매 이벤트가 없습니다.')
    with col2:
        st.subheader('기기별 이벤트 비중')
        if 'device_category' in data and data.device_category.notna().any():
            devices=data.assign(device_category=data.device_category.fillna('미상')).groupby('device_category',as_index=False)['count'].sum(); plot(devices,x='device_category',chart='도넛',color='device_category')
        else: st.info('기기 정보가 없습니다.')
    cases=analyze_marketing(data)
    st.subheader('우선 살펴볼 마케팅 과제')
    observed=[case for case in cases if case['status']=='관측됨']
    if observed:
        for case in observed[:3]: st.write(f"**{case['business_problem']}** · {case['confirmed_facts']}")
        st.caption('관측된 차이이며 원인과 전략 효과는 추가 검증이 필요합니다.')
        st.button('성과 진단에서 자세히 보기',on_click=navigate,args=('MarketingDiagnosis',))
    else: st.info('현재 조건에서 탐색 기준을 충족한 과제가 없거나 비교 자료가 부족합니다.')
    signals=volume_anomalies(data,date_column='event_date',count_column='count')
    st.subheader('먼저 살펴볼 변화 신호')
    if signals.empty: st.info('조건에 맞는 급변이 없거나 비교 기간이 부족합니다.')
    else:
        for row in signals.sort_values('date',ascending=False).head(3).to_dict('records'):
            st.write(f"**{row['date']} · {LABELS.get(row['event_name'],row['event_name'])}** — 기준 {row['baseline']:,.0f}건 대비 {row['observed']:,.0f}건 ({row['change_ratio']:+.1%}). 원인은 추가 확인이 필요합니다.")
    event_text=f"{m['events']:,.0f}건" if pd.notna(m['events']) else '평가 불가'
    purchase_text=f"{m['purchase']:,.0f}건" if pd.notna(m['purchase']) else '평가 불가'
    summary=f"# MARKSCOPE 마케팅 데이터 요약\n\n출처: {report['source']}\n\n기간: {data.date.min().date()} ~ {data.date.max().date()}\n\n관측 이벤트: {event_text}\n\n구매 이벤트: {purchase_text}\n\n변화 신호: {len(signals):,}건\n\n원인은 확인되지 않았습니다.\n"
    st.download_button('보고서 내보내기',summary,'dashboard_summary.md',mime='text/markdown')
    st.download_button('현재 필터 데이터 CSV 다운로드',data.drop(columns=['date','count']).to_csv(index=False).encode('utf-8-sig'),'filtered_data.csv',mime='text/csv')
    st.button('데이터 변경',on_click=navigate,args=('Import',))


def analysis() -> None:
    st.header('고객 행동 분석')
    st.write('기간과 기기를 선택하고 고객 행동과 변화 추세를 살펴봅니다.')
    report,data=active_data()
    if data is None or data.empty: return
    trend,behavior,device,correlation,free=st.tabs(['추세 분석','고객 행동 분석','기기 및 요일','상관관계','자유 탐색'])
    names=sorted(data.event_name.dropna().astype(str).unique())
    default=[x for x in ['session_start','purchase'] if x in names] or names[:1]
    with trend:
        selected=st.multiselect('비교할 이벤트',names,default=default,format_func=lambda x:LABELS.get(x,x))
        grain=st.selectbox('집계 단위',['일별','주별','월별','요일별'])
        chart=st.selectbox('차트 유형',['꺾은선','막대','누적 막대','영역','도넛','데이터 테이블'])
        advanced=st.expander('고급 비교 설정')
        with advanced:
            ma=st.checkbox('이동 평균 표시 (3개 관측 기간)')
            baseline=st.checkbox('이전 관측일 기준선 및 변화 신호 표시')
            compare=st.checkbox('이전 같은 길이 기간 비교')
            by_device=st.checkbox('기기별 비교')
        periodic=grain in ('주별','월별')
        if periodic:
            policy=st.radio('불완전한 기간 처리', ['불완전한 기간 제외','관측 일평균으로 비교','관측 합계로 비교 (주의)'], horizontal=True,
                            help='관측되지 않은 날짜·기기는 0으로 추정하지 않습니다. 일평균은 완전히 관측된 날짜만 사용합니다.')
        else: policy='관측 합계로 비교 (주의)'
        normalize=st.checkbox('첫 완전 기간을 100으로 맞춰 비교' if periodic else '첫 관측값을 100으로 맞춰 비교',value=len(selected)>1,
                              help='주별·월별은 각 계열의 첫 완전한 달력 기간을 기준으로 삼습니다.') if chart in ('꺾은선','막대','영역') else False
        subset=data[data.event_name.isin(selected)]
        device_series=by_device and 'device_category' in subset.columns
        series_columns=['event_name']+(['device_category'] if device_series else [])
        if periodic:
            devices=st.session_state.get('analysis_devices') if 'device_category' in subset else None
            all_periods=aggregate_periods(subset,grain,by_device=by_device,expected_devices=devices)
            partial=int((~all_periods['is_complete']).sum()) if not all_periods.empty else 0
            if partial:
                text=f'불완전하거나 수집 여부를 확인할 수 없는 계열·기간 {partial:,}개가 있습니다. 관측되지 않은 날짜는 0으로 간주하지 않습니다.'
                if policy=='불완전한 기간 제외': st.info(text+' 그래프에서 제외합니다.')
                else: st.warning(text+' 기간의 합계나 일평균을 비교할 때 신중히 해석하세요.')
            if policy=='관측 일평균으로 비교':
                value_column='daily_average'; comparison_label='관측 일평균'
                st.caption('관측 일수는 값이 하나 이상 있는 날짜이며, 비교 가능 일수는 선택 기기가 모두 관측되고 값이 결측이 아닌 날짜입니다. 일평균은 비교 가능 일수만 사용합니다. 실제 0건과 미수집은 구분할 수 없습니다.')
            else:
                value_column='count'; comparison_label='관측 합계'
            if normalize:
                all_periods,references=normalize_periods(all_periods,value_column=value_column,series_columns=series_columns)
                if not references.empty:
                    refs=references.copy()
                    refs['기준 기간']=refs['period'].dt.strftime('%Y-%m-%d').fillna('없음')+' ~ '+refs['period_end'].dt.strftime('%Y-%m-%d').fillna('없음')
                    refs['기준 실제 발생량']=refs['count']
                    refs['기준 비교값']=refs[value_column]
                    refs=refs.rename(columns={'event_name':'이벤트','device_category':'기기','reason':'판단 불가 사유'})
                    refs=refs[[c for c in ['이벤트','기기','기준 기간','기준 실제 발생량','기준 비교값','판단 불가 사유'] if c in refs.columns]]
                    st.caption('정규화 기준: 각 계열에서 처음으로 완전히 관측된 달력 기간. 기준값이 0이면 계산하지 않습니다.')
                    st.dataframe(refs,hide_index=True,width='stretch')
            result=all_periods[all_periods['is_complete']].copy() if policy=='불완전한 기간 제외' else all_periods.copy()
            if not all_periods.empty:
                with st.expander('전체 기간의 관측 일수 확인'):
                    st.dataframe(all_periods.rename(columns={'period':'기간 시작','period_end':'기간 종료','event_name':'이벤트','device_category':'기기','count':'실제 발생량','observed_days':'관측 일수','valid_days':'비교 가능 일수','expected_days':'전체 일수','is_complete':'완전한 기간','daily_average':'관측 일평균'}),hide_index=True,width='stretch')
        else:
            result=aggregate(subset,grain,by_device=by_device)
            value_column='count'; comparison_label='이벤트 수'
        if result.empty: st.info('선택한 조건에서 표시할 완전한 기간 또는 이벤트가 없습니다.')
        else:
            if device_series:
                result['series']=result.event_name.astype(str)+' · '+result.device_category.astype(str)
            else: result['series']=result.event_name.map(lambda x:LABELS.get(x,x))
            result['comparison_value']=result[value_column]
            if normalize and not periodic:
                first=result.groupby('series')['comparison_value'].transform('first')
                result['normalized_index']=result['comparison_value'].div(first.where(first.ne(0))).mul(100)
                st.caption('첫 관측값이 0인 계열은 정규화할 수 없습니다.')
            if chart!='데이터 테이블':
                graph=result.copy()
                if periodic:
                    graph['실제 발생량']=graph['count']; graph['관측 일수']=graph['observed_days']; graph['비교 가능 일수']=graph['valid_days']; graph['전체 일수']=graph['expected_days']
                    # 부분 첫 주·월은 선택 범위의 첫 날짜에 배치해 시작 날짜 밖으로 잘리지 않게 한다.
                    start=pd.Timestamp(st.session_state['analysis_period'][0])
                    graph['plot_period']=graph['period'].clip(lower=start)
                    x_column='plot_period'
                else: x_column='period'
                if normalize:
                    if '실제 발생량' not in graph: graph['실제 발생량']=graph['count']
                    graph['count']=graph['normalized_index']
                    axis_label='정규화 지수'
                else:
                    graph['count']=graph['comparison_value']
                    axis_label=comparison_label
                if graph['count'].notna().any():
                    plot(graph,x=x_column,chart=chart,color='series',y_label=axis_label,
                         date_bounds=st.session_state.get('analysis_period') if grain!='요일별' else None,reference_line=normalize)
                else: st.warning('사용 가능한 정규화 기준 또는 관측값이 없어 그래프를 표시할 수 없습니다.')
            if ma:
                result['이동 평균']=result.groupby('series')['comparison_value'].transform(lambda x:x.rolling(3,min_periods=3).mean())
                st.caption('이동 평균은 선택한 비교값의 직전 3개 관측 기간을 사용합니다.')
                moving=result.copy(); moving['실제 발생량']=moving['count']
                if periodic:
                    moving['관측 일수']=moving['observed_days']; moving['비교 가능 일수']=moving['valid_days']; moving['전체 일수']=moving['expected_days']
                    moving['plot_period']=moving['period'].clip(lower=pd.Timestamp(st.session_state['analysis_period'][0]))
                plot(moving,x='plot_period' if periodic else 'period',y='이동 평균',color='series',y_label='이동 평균',date_bounds=st.session_state.get('analysis_period') if grain!='요일별' else None)
            if baseline:
                if grain != '일별': st.info('기준선은 일별 집계에서만 표시합니다.')
                else: signal_chart(data[data.event_name.isin(selected)])
            if compare:
                original=prepare(report['events'],report['kind']); datesel=st.session_state['analysis_period']; duration=(datesel[1]-datesel[0]).days+1
                devices=st.session_state.get('analysis_devices') if 'device_category' in original else None
                previous=filter_data(original,datesel[0]-timedelta(days=duration),datesel[0]-timedelta(days=1),devices,selected)
                if previous.empty or previous['count'].isna().all(): st.info('비교할 이전 기간의 관측 데이터가 없어 판단할 수 없습니다.')
                else: st.write(f"이전 {duration}일 관측 이벤트: {previous['count'].sum(min_count=1):,.0f}건 (기간이 불완전할 수 있음)")
            st.dataframe(result,hide_index=True,width='stretch')
            st.download_button('차트 집계 CSV 다운로드',result.to_csv(index=False).encode('utf-8-sig'),'chart_data.csv',key='chart_csv')
    with behavior:
        st.caption('이벤트별 관측 건수입니다. 순차 퍼널이나 이탈률이 아닙니다.')
        counts=data.groupby('event_name',as_index=False)['count'].sum().sort_values('count',ascending=False)
        counts['event_name']=counts.event_name.map(lambda x:LABELS.get(x,x)); plot(counts,x='event_name',chart='막대',color='event_name')
    with device:
        if 'device_category' not in data or data.device_category.isna().all(): st.info('기기 정보가 없습니다.')
        else:
            by=aggregate(data,'일별',by_device=True).groupby(['period','device_category'],as_index=False)['count'].sum()
            by['요일']=by.period.dt.day_of_week
            means=by.groupby(['요일','device_category'],as_index=False)['count'].mean()
            means['요일']=means['요일'].map(dict(enumerate(['월','화','수','목','금','토','일'])))
            plot(means,x='요일',chart='막대',color='device_category',y_label='관측일 평균 이벤트 수')
            by['유형']=by.period.dt.day_of_week.map(lambda d:'주말' if d>=5 else '평일')
            st.dataframe(by.groupby(['유형','device_category'],as_index=False)['count'].mean().rename(columns={'count':'관측일 평균 이벤트 수','device_category':'기기'}),hide_index=True,width='stretch')
            st.caption('관측된 기기·날짜의 일평균이며, 관측되지 않은 날을 0으로 가정하지 않습니다.')
    with correlation:
        daily=aggregate(data,'일별').pivot_table(index='period',columns='event_name',values='count',aggfunc='sum')
        corr=daily.corr(min_periods=3)
        st.caption('같은 관측일의 이벤트 수를 비교합니다. 상관관계는 인과관계가 아닙니다. 관측이 없는 날을 0으로 가정하지 않습니다.')
        if corr.empty or corr.notna().sum().sum()==0: st.info('상관관계를 계산할 관측일이 부족합니다.')
        else: st.plotly_chart(px.imshow(corr,text_auto='.2f',color_continuous_scale='RdBu_r',zmin=-1,zmax=1),width='stretch')
    with free:
        st.write('관측일의 이벤트 분포와 관계를 살펴봅니다.')
        freechart=st.selectbox('자유 탐색 차트',['산점도','박스플롯','히트맵','데이터 테이블'])
        daily=aggregate(data,'일별').pivot_table(index='period',columns='event_name',values='count',aggfunc='sum')
        if freechart=='산점도' and len(daily.columns)>=2:
            x=st.selectbox('가로축 이벤트',list(daily.columns),format_func=lambda v:LABELS.get(v,v))
            y=st.selectbox('세로축 이벤트',list(daily.columns),index=1,format_func=lambda v:LABELS.get(v,v))
            pair=daily[[x,y]].dropna() if x!=y else daily[[x]].dropna()
            if x==y: st.info('서로 다른 이벤트를 선택하세요.')
            elif pair.empty: st.info('동시에 관측된 날짜가 없습니다.')
            else: st.plotly_chart(px.scatter(pair,x=x,y=y,hover_name=pair.index,labels={x:LABELS.get(x,x),y:LABELS.get(y,y)}),width='stretch')
        elif freechart=='박스플롯':
            values=aggregate(data,'일별'); st.plotly_chart(px.box(values,x='event_name',y='count',color='event_name',labels={'event_name':'이벤트','count':'일별 이벤트 수'}),width='stretch')
        elif freechart=='히트맵':
            pivot=aggregate(data,'요일별').pivot_table(index='event_name',columns='period',values='count',aggfunc='sum')
            if not pivot.empty: st.plotly_chart(px.imshow(pivot,aspect='auto',labels={'x':'요일 (월=0)','y':'이벤트','color':'이벤트 수'}),width='stretch')
        elif freechart=='데이터 테이블': st.dataframe(data,hide_index=True,width='stretch')
        else: st.info('서로 다른 이벤트가 두 가지 이상 필요합니다.')


def _scoped_report(report: dict, data: pd.DataFrame) -> dict:
    """필터된 이벤트는 다시 검사하며 불완전한 원장 대조를 하지 않는다."""
    from growth_signal.ui.monitor import build_report
    clean=data.drop(columns=['date','count'])
    if len(data)==len(report['events']): return report
    if report['kind']=='aggregate':
        scoped=dict(report); scoped['events']=clean; scoped['anomalies']=volume_anomalies(clean,count_column='events'); return scoped
    return build_report(clean,None,report['source'],missing=report.get('missing_columns'))


def signal_chart(data: pd.DataFrame) -> None:
    """같은 이벤트의 이전 관측값 중앙값과 변화 신호를 함께 표시한다."""
    if data.empty: return
    daily=aggregate(data,'일별').sort_values(['event_name','period'])
    fig=go.Figure()
    for name,group in daily.groupby('event_name'):
        base=group['count'].shift(1).rolling(7,min_periods=3).median()
        fig.add_trace(go.Scatter(x=group.period,y=group['count'],name=f'{LABELS.get(name,name)} 관측',mode='lines+markers',hovertemplate='<b>%{fullData.name}</b><br>날짜: %{x|%Y-%m-%d}<br>실제 발생량: %{y:,.0f}건<extra></extra>'))
        fig.add_trace(go.Scatter(x=group.period,y=base,name=f'{LABELS.get(name,name)} 기준',mode='lines',line={'dash':'dot'},customdata=group['count'].to_numpy().reshape(-1,1),hovertemplate='<b>%{fullData.name}</b><br>날짜: %{x|%Y-%m-%d}<br>실제 발생량: %{customdata[0]:,.0f}건<br>기준: %{y:,.2f}건<extra></extra>'))
        signal=(base>=5)&((group['count']<base*.5)|(group['count']>base*2))
        fig.add_trace(go.Scatter(x=group.loc[signal,'period'],y=group.loc[signal,'count'],name=f'{LABELS.get(name,name)} 변화 신호',mode='markers',marker={'symbol':'diamond','size':10},hovertemplate='<b>%{fullData.name}</b><br>날짜: %{x|%Y-%m-%d}<br>실제 발생량: %{y:,.0f}건<extra></extra>'))
    fig.update_layout(template='plotly_white',yaxis_title='이벤트 수',xaxis_title='날짜')
    bounds=st.session_state.get('analysis_period')
    if bounds and len(bounds)==2: fig=set_analysis_date_range(fig,*bounds)
    show_line_chart(fig,temporal=True)


def diagnostics() -> None:
    """필터 범위에서 품질, 신호 및 KPI 위험을 구분한다."""
    from growth_signal.ui.decision import show
    st.header('데이터 진단')
    st.write('관측된 규칙 위반과 통계적 변화 신호를 확인합니다. 원인은 별도 조사해야 합니다.')
    report,data=active_data()
    if data is None or data.empty: return
    scoped=_scoped_report(report,data)
    if report.get('orders') is not None and scoped.get('orders') is None:
        st.info('부분 기간 또는 기기 선택에서는 원장의 동일 범위를 확정할 수 없어 대조를 보류합니다.')
    previous=st.session_state.monitor; st.session_state.monitor=scoped
    try:
        quality,anomalies,kpi,detail=st.tabs(['품질 검사','이상 징후','KPI 신뢰성','상세 진단'])
        with quality: show('WorkspaceQuality')
        with anomalies:
            signals=scoped['anomalies']
            st.caption('선택 기간에서 이전 최대 7개 관측일 중앙값과 비교합니다. 신호는 원인이나 장애 확정이 아닙니다.')
            st.metric('변화 신호',f'{len(signals):,}건')
            if signals.empty: st.info('조건에 맞는 변화가 없거나 비교 기간이 부족합니다.')
            else:
                names=sorted(signals.event_name.unique())
                name=st.selectbox('신호 이벤트',names,format_func=lambda x:LABELS.get(x,x))
                rows=signals[signals.event_name.eq(name)].sort_values('date',ascending=False)
                daily=aggregate(data[data.event_name.eq(name)],'일별')
                if not daily.empty: signal_chart(data[data.event_name.eq(name)])
                display=rows[['date','event_name','observed','baseline','change_ratio']].copy()
                display['change_ratio']=display.change_ratio.map(lambda x:f'{x:+.1%}')
                st.dataframe(display.rename(columns={'date':'날짜','event_name':'이벤트','observed':'관측값','baseline':'비교 기준값','change_ratio':'변화율'}),hide_index=True,width='stretch')
                choice=st.selectbox('상세 날짜',list(range(len(rows))),format_func=lambda i:str(rows.iloc[i]['date']))
                row=rows.iloc[choice]
                st.write(f"**확인된 사실:** {row['evidence']}")
                st.write(f"**가능한 원인:** {row['hypothesis']}")
                st.write(f"**추가 확인:** {row['needed_data']}")
                st.write(f"**권장 대응:** {row['action']}")
        with kpi:
            show('KPI'); show('Decision')
        with detail: show('WorkspaceDiagnosis')
    finally: st.session_state.monitor=previous


def insights() -> None:
    """관측값에 근거한 간결한 요약과 기존 대응 보고서를 제공한다."""
    from growth_signal.ui.decision import show
    st.header('인사이트 및 보고서')
    st.write('선택한 데이터의 관측 결과와 확인이 필요한 대응을 정리합니다.')
    report,data=active_data()
    if data is None or data.empty: return
    scoped=_scoped_report(report,data); signals=scoped['anomalies']; m=metrics(data)
    st.subheader('분석 요약')
    event_text=f"{m['events']:,.0f}건" if pd.notna(m['events']) else '평가 불가'
    purchase_text=f"{m['purchase']:,.0f}건" if pd.notna(m['purchase']) else '평가 불가'
    st.write(f"선택한 기간의 이벤트는 **{event_text}**이며 이 중 구매 이벤트는 **{purchase_text}**입니다.")
    st.write(f"이전 관측 기간과 비교한 변화 신호는 **{len(signals):,}건**입니다. 신호는 실제 행동 변화 또는 측정 변화일 수 있습니다.")
    if not signals.empty:
        row=signals.sort_values('date',ascending=False).iloc[0]
        st.info(f"최근 신호: {row['date']} {LABELS.get(row['event_name'],row['event_name'])}, 기준 {row['baseline']:,.0f}건 → 관측 {row['observed']:,.0f}건 ({row['change_ratio']:+.1%}). 수집 완료와 유입 변화를 함께 확인하세요.")
    st.caption('독립 원장이나 광고비가 없다면 실제 누락·매출 오차·ROAS를 판단할 수 없습니다.')
    include_counts=st.checkbox('보고서에 이벤트 요약 포함',value=True)
    include_signals=st.checkbox('보고서에 변화 신호 요약 포함',value=True)
    summary=(f"# MARKSCOPE 분석 요약\n\n출처: {report['source']}\n\n기간: {data.date.min().date()} ~ {data.date.max().date()}\n\n")
    if include_counts: summary+=f"관측 이벤트: {event_text}\n\n구매 이벤트: {purchase_text}\n\n"
    if include_signals: summary+=f"변화 신호: {len(signals):,}건\n\n"
    summary+='원인과 실제 손실은 확인되지 않았습니다.\n'
    st.download_button('분석 요약 다운로드',summary,'analysis_summary.md',mime='text/markdown')
    previous=st.session_state.monitor; st.session_state.monitor=scoped
    try:
        with st.expander('기술적 장애 대응 보고서'): show('Reports')
    finally: st.session_state.monitor=previous
