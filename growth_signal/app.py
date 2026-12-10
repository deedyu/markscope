"""MARKSCOPE 마케팅 분석 및 실험 화면."""
from pathlib import Path
from io import BytesIO
import sys
import json
import time
import re
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import yaml

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from growth_signal.src.data_generator import SimulationConfig, generate_data
from growth_signal.src.fault_injector import FAULTS, inject_faults
from growth_signal.src.validator import validate, summarize_rules
from growth_signal.src.impact_analyzer import analyze, breakdown
from growth_signal.src.health_score import score
from growth_signal.src.anomaly_detector import detect
from growth_signal.src.evaluation import evaluate
from growth_signal.src.experiment_simulator import simulate_ab, assess_ab
from growth_signal.src.data_loader import filter_period, load_public_csv, datalayer_to_events, CSV_SCHEMAS
from growth_signal.ui.navigation import GROUPS, sidebar, steps, navigate
from growth_signal.ui.home import home
from growth_signal.ui.monitor import dashboard, import_page
from growth_signal.ui.decision import show as decision_page
from growth_signal.ui import analytics, marketing
from growth_signal.ui.guide import page_help, show_guide
from growth_signal.ui.line_chart import show_line_chart

def display_document(path: Path) -> None:
    """기록 파일은 보존하고 사용자에게 표시되는 제품명만 통일한다."""
    text=path.read_text(encoding='utf-8')
    for old in ('GROWTH OS','Growth OS','GROWTH SIGNAL','Growth Signal'):
        text=text.replace(old,'MARKSCOPE')
    st.markdown(text)


def clear_ab_result() -> None:
    """실험 설정이 바뀌면 이전 결과를 지운다."""
    st.session_state.pop('ab_result',None)

def clear_period_results() -> None:
    """다른 기간의 검증 결과가 남지 않도록 한다."""
    st.session_state.pop('results',None)
    st.session_state.pop('duration',None)

def public_csv_view() -> None:
    """공개 CSV를 시뮬레이션과 별도로 읽고 집계 단위를 표시한다."""
    st.caption('PUBLIC DATA MODE · 독립 원장 없음: 누락률 및 실제 매출 측정 오차는 판단 불가')
    options=list(CSV_SCHEMAS); saved=st.session_state.get('public_saved_kind',options[0])
    kind=st.selectbox('CSV 결과 유형',options,index=options.index(saved) if saved in options else 0); st.session_state.public_saved_kind=kind
    st.caption('필수 열: '+', '.join(sorted(CSV_SCHEMAS[kind])))
    upload=st.file_uploader('BigQuery 결과 CSV',type='csv')
    if upload is not None:
        st.session_state.public_bytes=upload.getvalue(); st.session_state.public_name=upload.name
    content=st.session_state.get('public_bytes')
    if content is not None:
        st.caption('현재 파일: '+st.session_state.get('public_name','공개 CSV'))
        try:
            frame,summary=load_public_csv(content,kind)
            if 'event_date' in frame:
                raw=frame.event_date.astype('string').str.replace(r'^(\d{4})(\d{2})(\d{2})$',r'\1-\2-\3',regex=True)
                dates=pd.to_datetime(raw,errors='coerce',utc=True)
                if dates.notna().any():
                    bounds=(dates.min().date(),dates.max().date())
                    selection=st.date_input('공개 CSV 날짜 (속성 시간대)',value=bounds,key='public_period')
                    if len(selection)==2:
                        frame=frame.loc[(dates>=pd.Timestamp(selection[0],tz='UTC')) & (dates<pd.Timestamp(selection[1]+pd.Timedelta(days=1),tz='UTC'))].copy()
                        st.caption(f'날짜를 해석할 수 없어 제외된 행: {dates.isna().sum()}')
                else: st.warning('해석할 수 있는 날짜가 없습니다. 기간 필터를 적용하지 않았습니다.')
            summary['선택 행 수']=len(frame); st.json(summary); st.dataframe(frame,width='stretch',hide_index=True)
            if 'event_name' in frame and not frame.empty:
                if kind=='원시 이벤트': counts=frame.event_name.value_counts()
                else:
                    countcol='events' if 'events' in frame else 'event_count' if 'event_count' in frame else None
                    counts=frame.groupby('event_name')[countcol].sum(min_count=1) if countcol else None
                if counts is not None: st.bar_chart(counts)
            numeric=frame.select_dtypes(include='number').columns.tolist()
            if numeric and not frame.empty:
                column=st.selectbox('수치 열 분포',numeric)
                st.write({'유효 값 수':int(frame[column].count()),'최솟값':float(frame[column].min()) if frame[column].notna().any() else None,'최댓값':float(frame[column].max()) if frame[column].notna().any() else None})
            st.caption('집계된 고유 사용자 수는 행 간 중복 가능하므로 합산하지 않습니다. 공개 데이터의 event_date는 GA 속성 시간대 날짜입니다.')
        except ValueError as exc: st.error(str(exc))

def sample_view() -> None:
    """작은 가상 기준 샘플을 표시한다."""
    choice=st.selectbox('데이터 선택',['상품','고객','주문','주문 상세','이벤트'])
    files={'상품':'sample_products.csv','고객':'sample_users.csv','주문':'sample_orders.csv','주문 상세':'sample_order_items.csv'}
    frame=pd.DataFrame([json.loads(x) for x in (ROOT/'data/raw/sample_events.jsonl').read_text().splitlines()]) if choice=='이벤트' else pd.read_csv(ROOT/'data/reference'/files[choice])
    st.dataframe(frame,hide_index=True,width='stretch')


def trace_view() -> None:
    """dataLayer 로그를 원장 없이 내부 스키마에 비교한다."""
    st.caption('테스트 이벤트 로그 · 원본에 없는 식별 정보는 수집 실패의 증거가 아니며 원장 대조는 판단 불가입니다.')
    upload=st.file_uploader('dataLayer JSON 가져오기',type='json',key='manager_trace')
    if upload is not None:
        content=upload.getvalue()
        if content != st.session_state.get('trace_bytes'): st.session_state.pop('trace_results',None)
        st.session_state.trace_bytes=content; st.session_state.trace_name=upload.name
    content=st.session_state.get('trace_bytes')
    if content is not None:
        try:
            imported=datalayer_to_events(content); st.caption('현재 파일: '+st.session_state.get('trace_name','테스트 로그')); st.dataframe(imported,width='stretch')
            if st.button('추적 로그 검증'): st.session_state.trace_results=validate(imported)
            if 'trace_results' in st.session_state:
                finding=st.session_state.trace_results; st.dataframe(summarize_rules(finding,imported),hide_index=True); st.dataframe(finding,hide_index=True)
        except ValueError as exc: st.error(f'파일 형식을 확인해 주세요: {exc}')

def reset_simulation() -> None:
    """시뮬레이션과 파생 결과를 안전하게 초기화한다."""
    for key in ['dataset','corrupt','manifest','results','duration','scenario','simulation_period']:
        st.session_state.pop(key,None)

def clear_injection() -> None:
    """변경된 주입 설정에 오래된 결과를 연결하지 않는다."""
    for key in ['corrupt','manifest','results','duration','scenario']:
        st.session_state.pop(key,None)

st.set_page_config(page_title='MARKSCOPE',page_icon='📈',layout='wide')
if st.session_state.pop('_reset_period',False):
    st.session_state.pop('simulation_period',None)
menu=sidebar()
if menu != '홈':
    st.caption('FROM CUSTOMER DATA TO MARKETING ACTION')
    st.title('MARKSCOPE')
steps(menu)
page_help(menu)

# 모든 시뮬레이션 분석에서 같은 UTC 기간을 사용한다.
if 'dataset' in st.session_state and menu in {'Data Explorer','Event Inspector','Overview','Quality','Impact Analyzer','Incident Center','Test Results'}:
    base=st.session_state.dataset
    bounds=pd.to_datetime(base['events']['event_timestamp'],utc=True,errors='coerce').dropna()
    if not bounds.empty:
        selection=st.sidebar.date_input('시뮬레이션 공통 기간 (UTC)',value=(bounds.min().date(),bounds.max().date()),key='simulation_period',on_change=clear_period_results)
        if len(selection)==2:
            start_date,end_date=selection
            data=dict(base)
            data['events'],unknown_normal=filter_period(base['events'],'event_timestamp',start_date,end_date,'event_date')
            orders,unknown_orders=filter_period(base['orders'],'order_timestamp',start_date,end_date)
            data['orders']=orders
            data['order_items']=base['order_items'][base['order_items'].transaction_id.isin(orders.transaction_id)].copy()
            events,unknown_events=filter_period(st.session_state.get('corrupt',base['events']),'event_timestamp',start_date,end_date,'event_date')
            st.sidebar.caption(f'UTC 양끝 날짜 포함 · 날짜 판단 불가 제외: 이벤트 {unknown_events}건, 주문 {unknown_orders}건')
        else:
            st.sidebar.warning('기간 시작일과 종료일을 모두 선택하세요.'); st.stop()
if menu=='Dashboard':
    analytics.home()
elif menu=='Analysis':
    analytics.analysis()
elif menu=='MarketingDiagnosis':
    marketing.diagnosis()
elif menu=='Strategy':
    marketing.strategies()
elif menu=='MarketingReport':
    marketing.report_page()
elif menu=='Manage':
    tab1,tab2,tab3,tab4=st.tabs(['데이터 가져오기','연결 및 분석 범위','원본 데이터','샘플 및 추가 데이터'])
    with tab1: import_page()
    with tab2:
        if st.session_state.get('monitor') is not None:
            active=st.session_state.monitor
            decision_page('Capability')
            st.write(f"입력 행: {len(active['events']):,}개")
            if active['kind']=='aggregate':
                counts=pd.to_numeric(active['events']['events'],errors='coerce')
                st.write(f"관측된 이벤트 수 합계: {counts.sum():,.0f}건 · 이벤트 수 결측 행: {counts.isna().sum():,}개")
                st.caption('집계 행의 users는 중복 가능성이 있어 합산하지 않습니다.')
        else: st.info('데이터를 가져오면 분석 가능 범위를 표시합니다.')
    with tab3:
        report=st.session_state.get('monitor')
        if report is not None:
            original=report.get('original_bytes'); filename=report.get('filename','')
            if original is not None:
                st.caption('업로드한 원본 파일의 내용입니다. 분석용 표준화 데이터와 별도로 보존합니다.')
                try:
                    if filename.lower().endswith('.csv'): raw_view=pd.read_csv(BytesIO(original),dtype=object)
                    else:
                        text=original.decode('utf-8-sig').strip()
                        try: records=json.loads(text)
                        except json.JSONDecodeError: records=[json.loads(line) for line in text.splitlines() if line.strip()]
                        raw_view=pd.DataFrame(records)
                    st.dataframe(raw_view,hide_index=True,width='stretch')
                    st.download_button('원본 파일 다운로드',original,filename or 'original.csv')
                except (ValueError,UnicodeError,pd.errors.ParserError) as exc: st.warning(f'원본 미리보기를 만들 수 없습니다: {exc}')
            else:
                st.caption('시연용으로 생성된 이벤트 데이터입니다.')
                st.dataframe(report['events'],hide_index=True,width='stretch')
        else: st.info('아직 가져온 데이터가 없습니다.')
    with tab4:
        source=st.radio('데이터 출처',['공개 데이터 CSV','기본 샘플 데이터','테스트 이벤트 로그'],horizontal=True)
        if source=='공개 데이터 CSV': public_csv_view()
        elif source=='기본 샘플 데이터': sample_view()
        else: trace_view()
elif menu=='Diagnostics':
    analytics.diagnostics()
elif menu=='Insights':
    analytics.insights()
elif menu=='Import':
    import_page()
elif menu in {'Capability','WorkspaceQuality','WorkspaceDiagnosis','KPI','Decision','Reports'}:
    decision_page(menu)
elif menu=='홈':
    st.caption('RESEARCH LAB · 검증용 오류 주입 실험')
    home()
elif menu in {'데이터 모델','Tracking Plan','Data Dictionary'}:
    file={'데이터 모델':'DATA_MODEL.md','Tracking Plan':'TRACKING_PLAN.md','Data Dictionary':'DATA_DICTIONARY.md'}[menu]
    display_document(ROOT/'docs'/file)
elif menu=='검증 규칙':
    st.dataframe(pd.DataFrame(yaml.safe_load((ROOT/'config/validation_rules.yaml').read_text())['rules']),hide_index=True,width='stretch')
elif menu=='샘플 데이터':
    sample_view()
elif menu=='Fault Injection Lab':
    st.header('오류 시뮬레이션')
    st.caption('STEP 1–2 · 정상 데이터와 오류를 직접 설정합니다. 숫자는 가상 데이터 기준입니다.')
    st.info('새 생성은 이전 시뮬레이션과 검증 결과를 교체합니다. 주입은 정상 데이터의 사본에 적용됩니다.')
    with st.form('generate'):
        c1,c2,c3=st.columns(3); customers=c1.number_input('고객 수',1,10000,1000); days=c2.number_input('기간 (일)',1,365,30); seed=c3.number_input('랜덤 시드',0,1000000,42)
        generate=st.form_submit_button('정상 데이터 생성')
    if generate:
        try:
            st.session_state.dataset=generate_data(SimulationConfig(customers=customers,days=days,seed=seed)); st.session_state.pop('corrupt',None); st.session_state.pop('manifest',None); st.session_state.pop('results',None); st.session_state.pop('scenario',None); st.session_state['_reset_period']=True; st.success('정상 가상 데이터를 생성했습니다.'); st.rerun()
        except ValueError as exc: st.error(str(exc))
    if 'dataset' in st.session_state:
        data=st.session_state.dataset; st.write(f"정상 이벤트 {len(data['events']):,}건 · 주문 {len(data['orders']):,}건")
        faults=st.multiselect('오류 유형',FAULTS,default=['purchase_missing'],on_change=clear_injection); rate=st.slider('오류별 주입률',0.0,1.0,0.1,0.01,on_change=clear_injection)
        if st.button('오류 주입'):
            with st.spinner('가상 이벤트에 오류를 적용하고 있습니다...'):
                st.session_state.corrupt,st.session_state.manifest=inject_faults(data['events'],faults,rate,seed=seed); st.session_state.pop('results',None)
        if 'manifest' in st.session_state:
            st.write('실제 주입 건수',len(st.session_state.manifest)); st.dataframe(st.session_state.manifest[['fault_type','affected_event_id','affected_transaction_id']],hide_index=True)
            st.download_button('오류 이벤트 JSONL 다운로드',st.session_state.corrupt.to_json(orient='records',lines=True,force_ascii=False),'corrupt_events.jsonl')
            st.button('다음 · 데이터 품질 진단 →',on_click=navigate,args=('Quality',))
        st.download_button('정상 이벤트 JSONL 다운로드',data['events'].to_json(orient='records',lines=True,force_ascii=False),'normal_events.jsonl')
        st.button('시뮬레이션 초기화',on_click=reset_simulation)
elif menu=='A/B Experiment Simulator':
    st.header('A/B 실험 분석')
    st.caption('가상 베르누이 실험이며 실제 고객 실험이 아닙니다.')
    if st.session_state.pop('_ab_preset',False):
        st.session_state.ab_n=10000; st.session_state.ab_a=.1; st.session_state.ab_b=.12; st.session_state.ab_missing=.5
    n=st.number_input('그룹별 사용자 수',min_value=1,max_value=100000,value=1000,key='ab_n',on_change=clear_ab_result)
    a=st.slider('A 실제 구매 확률',0.0,1.0,0.1,0.01,key='ab_a',on_change=clear_ab_result); b=st.slider('B 실제 구매 확률',0.0,1.0,0.12,0.01,key='ab_b',on_change=clear_ab_result); missing=st.slider('B 구매 이벤트 누락 확률',0.0,1.0,0.4,0.01,key='ab_missing',on_change=clear_ab_result)
    if st.button('A/B 실행'):
        st.session_state.ab_result=simulate_ab(n,a,b,missing)
    if 'ab_result' in st.session_state:
        result=st.session_state.ab_result; st.dataframe(result.rename(columns={'group':'그룹','users':'사용자','true_purchases':'정상 구매','observed_purchases':'측정 구매','true_conversion':'정상 구매율','observed_conversion':'측정 구매율','configured_missing_rate':'설정 누락률'}),hide_index=True,width='stretch')
        ab_chart=result.melt(id_vars='group',value_vars=['true_conversion','observed_conversion'],var_name='기준',value_name='구매율'); ab_chart['기준']=ab_chart['기준'].map({'true_conversion':'정상 원장','observed_conversion':'측정 이벤트'})
        fig=px.bar(ab_chart,x='group',y='구매율',color='기준',barmode='group',color_discrete_sequence=['#2563eb','#94a3b8']); fig.update_layout(height=300,margin=dict(l=0,r=0,t=10,b=0),legend_title_text=''); fig.update_yaxes(tickformat='.0%'); st.plotly_chart(fig,width='stretch')
        true_delta=result.loc[1,'true_conversion']-result.loc[0,'true_conversion']; measured_delta=result.loc[1,'observed_conversion']-result.loc[0,'observed_conversion']
        c1,c2,c3=st.columns(3); c1.metric('정상 전환율 차이',f'{true_delta:.2%}p'); c2.metric('측정 전환율 차이',f'{measured_delta:.2%}p'); c3.metric('우열 역전', '발생' if true_delta*measured_delta<0 else '확인되지 않음')
        if true_delta*measured_delta<0: st.warning('측정된 구매율의 우열이 정상 데이터와 반대입니다. 이벤트 누락이 실험 해석을 왜곡했는지 확인하세요.')
        else: st.info('이번 가상 실험에서는 구매율의 우열 역전이 확인되지 않았습니다.')
        stats=assess_ab(result,expected_a=.5)
        st.write('관측 차이 95% 정규 근사 신뢰구간:', stats['ci_95'] if stats['ci_95'] is not None else '표본 부족 · 평가 불가')
        st.write('양측 비율 검정 p값:', stats['p_value'] if stats['p_value'] is not None else '표본 부족 · 평가 불가')
        st.write('가상 고정 배정 1:1 SRM p값:', stats['srm_p_value'] if stats['srm_p_value'] is not None else '평가 불가')
        st.caption('독립 사용자와 충분한 성공·실패 수를 가정합니다. 고정 배정 시연의 SRM은 실제 무작위 배정 검증이 아닙니다. 반복 확인, 표본 편향과 이벤트 누락은 보정하지 않으며 통계적 유의성은 의사결정의 타당성을 보장하지 않습니다.')
elif menu=='Docs':
    st.header('기술 문서')
    st.caption('데이터 모델과 이벤트 설계, 검증 기준을 확인합니다.')
    tab1,tab2,tab3,tab4,tab5=st.tabs(['데이터 모델','Tracking Plan','데이터 사전','검증 규칙','추가 문서'])
    for tab,file in [(tab1,'DATA_MODEL.md'),(tab2,'TRACKING_PLAN.md'),(tab3,'DATA_DICTIONARY.md'),(tab4,'VALIDATION_RULES.md')]:
        with tab: display_document(ROOT/'docs'/file)
    with tab5:
        file=st.selectbox('문서 선택',['ARCHITECTURE.md','PROJECT_SPEC.md','BIGQUERY_GUIDE.md','GA4_GTM_GUIDE.md','LOOKER_STUDIO_GUIDE.md','EXPERIMENT_DESIGN.md','TEST_REPORT.md','DEVELOPMENT_LOG.md','EXTERNAL_SETUP.md','IMPLEMENTATION_STATUS.md'])
        display_document(ROOT/'docs'/file)
elif menu=='Guide':
    show_guide()
elif menu=='Tracking Documentation':
    file=st.selectbox('문서',['TRACKING_PLAN.md','DATA_DICTIONARY.md','DATA_MODEL.md','VALIDATION_RULES.md','PROJECT_SPEC.md','DEVELOPMENT_LOG.md','ARCHITECTURE.md','BIGQUERY_GUIDE.md','GA4_GTM_GUIDE.md','LOOKER_STUDIO_GUIDE.md','EXPERIMENT_DESIGN.md','TEST_REPORT.md'])
    display_document(ROOT/'docs'/file)
elif menu=='Data Explorer' and 'dataset' not in st.session_state:
    st.header('데이터 관리')
    st.caption('시뮬레이션, 공개 데이터, 테스트 이벤트 로그는 서로 독립적으로 사용합니다.')
    source=st.radio('데이터 출처',['공개 데이터 CSV','기본 샘플 데이터','테스트 이벤트 로그'],horizontal=True)
    if source=='공개 데이터 CSV': public_csv_view()
    elif source=='기본 샘플 데이터': st.caption('ORVEN의 작은 가상 테스트 샘플입니다.'); sample_view()
    else: trace_view()
    st.button('자동 검사할 데이터 가져오기 →',on_click=navigate,args=('Import',))
elif menu=='Event Inspector' and 'dataset' not in st.session_state:
    st.header('Event Inspector · 추적 로그')
    trace_view()
elif 'dataset' not in st.session_state:
    st.subheader('아직 분석할 데이터가 없습니다')
    st.info('먼저 가상 데이터를 만들거나 홈의 빠른 실험을 실행해 주세요.')
    st.button('오류 시뮬레이션으로 이동',on_click=navigate,args=('Fault Injection Lab',))
else:
    results=st.session_state.get('results')
    st.caption('SIMULATION MODE · ORVEN 가상 데이터 · 선택한 UTC 기간')
    if menu=='Quality':
        st.header('데이터 품질 진단')
        st.caption('STEP 3 · 이벤트 형식과 주문 원장을 대조해 데이터의 신뢰성을 살펴봅니다.')
        if st.button('품질 검증 실행',type='primary'):
            with st.spinner('이벤트와 주문을 대조하고 있습니다...'):
                started=time.perf_counter(); st.session_state.results=validate(events,orders,data['products'],data['order_items']); st.session_state.duration=time.perf_counter()-started; results=st.session_state.results
        if results is None:
            st.info('아직 검증 결과가 없습니다. 품질 검증 실행을 눌러 주세요.')
        else:
            summary=summarize_rules(results,events,orders,data['products']); applicable=summary[summary.status!='NOT_APPLICABLE']; passed=int(applicable.status.eq('PASS').sum()); pass_rate=passed/len(applicable) if len(applicable) else None
            findings=results[results.status.isin(['FAIL','WARNING'])]; health=score(results,len(events),len(orders))
            c1,c2,c3,c4,c5=st.columns(5)
            c1.metric('데이터 신뢰성 점수',f"{health['score']:.1f}" if health['score'] is not None else '—',help='프로젝트 자체 정의 점수. 적용 영역별 점수의 동일 가중 평균입니다.',border=True)
            c2.metric('검사 이벤트',f'{len(events):,}',help='선택한 UTC 기간의 이벤트 행 수입니다.',border=True)
            c3.metric('발견 건수',f'{len(findings):,}',help='FAIL과 WARNING 결과 행의 수입니다. 한 이벤트가 여러 건일 수 있습니다.',border=True)
            c4.metric('치명적 오류',f"{health['critical_count']:,}",help='프로젝트 기준 Critical FAIL 결과 행 수입니다.',border=True)
            c5.metric('규칙 통과율',f'{pass_rate:.1%}' if pass_rate is not None else '—',help='적용 가능한 규칙 중 PASS 규칙 비율입니다.',border=True)
            if health['critical']: st.error('치명적 오류가 발견되었습니다. 아래 근거를 확인하세요.')
            else: st.success('치명적 오류가 발견되지 않았습니다. 판단 불가 규칙도 확인하세요.')
            a,b=st.columns([1,1],gap='large')
            with a:
                st.subheader('품질 영역별 결과'); st.dataframe(pd.DataFrame(health['areas']).T,width='stretch')
            with b:
                st.subheader('오류 유형 분포')
                if findings.empty: st.info('표시할 발견 건수가 없습니다.')
                else:
                    rule_names={r['rule_id']:r['rule_name'] for r in yaml.safe_load((ROOT/'config'/'validation_rules.yaml').read_text())['rules']}; counts=findings.rule_id.map(lambda rid:rule_names.get(rid,rid)).value_counts().rename_axis('규칙').reset_index(name='발견 건수'); fig=px.bar(counts,y='규칙',x='발견 건수',orientation='h',color_discrete_sequence=['#2563eb']); fig.update_layout(height=280,margin=dict(l=0,r=0,t=10,b=0)); st.plotly_chart(fig,width='stretch')
            st.subheader('검증 상세')
            st.dataframe(summary,hide_index=True,width='stretch')
            if not findings.empty:
                fc1,fc2=st.columns(2); severity=fc1.multiselect('심각도 필터',sorted(findings.severity.unique()),default=sorted(findings.severity.unique())); rules=fc2.multiselect('오류 유형 필터',sorted(findings.rule_id.unique()),default=sorted(findings.rule_id.unique()))
                filtered=findings[findings.severity.isin(severity)&findings.rule_id.isin(rules)]; st.dataframe(filtered,width='stretch',hide_index=True)
                ids=filtered.event_id.dropna().astype(str).unique().tolist()
                if ids:
                    selected=st.selectbox('이벤트 상세 보기',ids); selected_rows=events[events.event_id.eq(selected)]
                    if not selected_rows.empty: st.json(selected_rows.iloc[0].to_dict())
                txs=filtered.transaction_id.dropna().astype(str).unique().tolist()
                if txs:
                    tx=st.selectbox('관련 주문 확인',txs); matched=orders[orders.transaction_id.eq(tx)]
                    if not matched.empty: st.dataframe(matched,hide_index=True,width='stretch')
                    else: st.caption('선택한 거래는 주문 원장에서 확인되지 않습니다.')
                st.download_button('검증 결과 다운로드',findings.to_csv(index=False).encode('utf-8-sig'),'validation.csv')
            st.button('다음 · 비즈니스 영향 분석 →',on_click=navigate,args=('Impact Analyzer',),type='primary')
    elif menu=='Data Explorer':
        st.header('데이터 관리'); st.caption('가상 데이터, 공개 결과, 테스트 로그를 구분하여 살펴봅니다.'); source=st.radio('데이터 출처',['정상 시뮬레이션','오류 포함 시뮬레이션','공개 데이터 CSV','기본 샘플 데이터','테스트 이벤트 로그'],horizontal=True,key='explorer_source')
        if source=='공개 데이터 CSV':
            public_csv_view()
        elif source=='기본 샘플 데이터':
            st.caption('ORVEN의 작은 가상 테스트 샘플입니다.'); sample_view()
        elif source=='테스트 이벤트 로그':
            trace_view()
        else:
            st.caption('SIMULATION MODE · ORVEN 가상 데이터')
            table=st.selectbox('테이블',['events','orders','order_items','products','users'])
            frame=events if source=='오류 포함 시뮬레이션' and table=='events' else data[table]
            if table=='events' and not frame.empty:
                st.caption('아래 필터는 이 표에만 적용되며 다른 메뉴의 지표에는 적용되지 않습니다.')
                names=st.multiselect('이벤트 필터',sorted(frame.event_name.dropna().unique()),default=sorted(frame.event_name.dropna().unique()))
                devices=st.multiselect('기기 필터',sorted(frame.device_category.dropna().unique()),default=sorted(frame.device_category.dropna().unique()))
                channels=st.multiselect('채널 필터',sorted(frame.source.dropna().unique()),default=sorted(frame.source.dropna().unique()))
                include_missing=st.checkbox('필터 필드 결측 행 포함',value=True)
                mask=frame.event_name.isin(names)&frame.device_category.isin(devices)&frame.source.isin(channels)
                if include_missing:
                    mask=(frame.event_name.isin(names)|frame.event_name.isna()) & (frame.device_category.isin(devices)|frame.device_category.isna()) & (frame.source.isin(channels)|frame.source.isna())
                frame=frame[mask]
            st.dataframe(frame,width='stretch',hide_index=True)
            st.download_button('조회 결과 CSV 다운로드',frame.to_csv(index=False).encode('utf-8-sig'),'explorer.csv')
        st.button('자동 검사할 데이터 가져오기 →',on_click=navigate,args=('Import',))
    elif menu=='Event Inspector':
        st.header('Event Inspector')
        inspector_mode=st.radio('검증 대상',['시뮬레이션','추적 로그'],horizontal=True)
        if inspector_mode=='추적 로그':
            trace_view()
            st.stop()
        if st.button('검증 실행'):
            started=time.perf_counter(); st.session_state.results=validate(events,orders,data['products'],data['order_items']); st.session_state.duration=time.perf_counter()-started; results=st.session_state.results
        if results is None: st.info('검증을 실행하세요.')
        elif results.empty: st.success('발견된 오류가 없습니다. 판단 불가 규칙을 확인하세요.'); st.dataframe(summarize_rules(results,events,orders,data['products']),hide_index=True)
        else:
            st.dataframe(summarize_rules(results,events,orders,data['products']),hide_index=True); levels=st.multiselect('심각도',sorted(results.severity.unique()),default=sorted(results.severity.unique())); st.dataframe(results[results.severity.isin(levels)],width='stretch',hide_index=True); st.download_button('검증 결과 CSV 다운로드',results.to_csv(index=False).encode('utf-8-sig'),'validation.csv')
    elif menu=='Overview':
        st.header('Overview'); metrics=analyze(events,orders)
        cols=st.columns(4); cols[0].metric('이벤트',f"{len(events):,}"); cols[1].metric('주문 원장 매출',f"₩{metrics['ledger_revenue']:,}"); cols[2].metric('측정 매출',f"₩{metrics['raw_revenue']:,}"); cols[3].metric('매출 측정 차이',f"₩{metrics['revenue_error']:,}")
        if results is None: st.info('Event Inspector에서 검증 후 데이터 신뢰성 점수를 확인할 수 있습니다.')
        else:
            health=score(results,len(events),len(orders)); st.error(f"Critical 검증 결과 {health['critical_count']}건") if health['critical'] else st.caption('Critical 검증 결과 없음'); st.metric('Data Health Score · 자체 정의',f"{health['score']:.1f}" if health['score'] is not None else '판단 불가'); st.dataframe(pd.DataFrame(health['areas']).T)
            if not results.empty: st.bar_chart(results.rule_id.value_counts())
    elif menu=='Impact Analyzer':
        st.header('비즈니스 영향 분석')
        st.caption('STEP 4 · 원장과 이벤트의 차이는 실제 매출 손실이 아닌 측정 차이입니다.')
        m=analyze(events,orders); cols=st.columns(4)
        cols[0].metric('원장 주문',f"{m['orders']:,}건",help='선택한 기간의 정상 주문 원장 건수입니다.')
        cols[1].metric('구매 이벤트',f"{m['purchase_events']:,}건",help='중복을 포함한 관측 구매 이벤트 건수입니다.')
        cols[2].metric('사용자 구매 전환율',f"{m['user_conversion']:.1%}" if m['user_conversion'] is not None else '—',help='관측된 고유 구매 사용자 / 관측된 고유 사용자입니다.')
        cols[3].metric('매출 측정 오차율',f"{m['revenue_error_rate']:.1%}" if m['revenue_error_rate'] is not None else '—',help='(원시 이벤트 매출 − 원장 매출) / 원장 매출입니다.')
        baseline=analyze(data['events'],orders); baseline_rate=baseline['user_conversion']
        st.caption('구매 사용자 전환율 비교 · 각 기간의 관측 사용자 기준 (중복 이벤트는 고유 사용자 수에 영향을 주지 않습니다).')
        ca,cb=st.columns(2); ca.metric('정상 이벤트 전환율',f'{baseline_rate:.1%}' if baseline_rate is not None else '—'); cb.metric('오류 포함 이벤트 전환율',f"{m['user_conversion']:.1%}" if m['user_conversion'] is not None else '—')
        cols=st.columns(4); cols[0].metric('원장 매출',f"₩{m['ledger_revenue']:,}",help='정상 주문 원장의 상품 매출 합계입니다.',border=True); cols[1].metric('원시 측정 매출',f"₩{m['raw_revenue']:,}",help='중복을 포함한 구매 이벤트 금액의 합계입니다.',border=True); cols[2].metric('중복 제거 후 매출',f"₩{m['deduplicated_revenue']:,}",help='거래 ID가 있는 이벤트에서 첫 구매만 합산합니다.',border=True); cols[3].metric('매출 측정 오차',f"₩{m['revenue_error']:,}",help='원시 이벤트 매출에서 원장 매출을 뺀 기록 차이입니다.',border=True)
        st.info('측정 오류를 확인하지 못하면 성과 하락을 실제 수요 감소로 해석해 광고 예산을 잘못 조정할 수 있습니다.')
        a,b=st.columns(2)
        with a:
            st.subheader('기기·채널별 측정 차이'); dimension=st.selectbox('분석 기준',['device_category','source'],format_func=lambda x:'기기' if x=='device_category' else '채널'); st.dataframe(breakdown(events,orders,dimension),hide_index=True,width='stretch')
            st.caption('세션 전체가 관측되지 않으면 세그먼트를 알 수 없습니다.')
        with b:
            st.subheader('행동별 도달 사용자'); funnel=pd.DataFrame({'단계':['상품 조회','장바구니','결제 시작','구매'],'사용자':[m['view_users'],m['cart_users'],m['checkout_users'],m['purchase_users']]}); fig=px.bar(funnel,x='단계',y='사용자',color_discrete_sequence=['#2563eb']); fig.update_layout(height=280,margin=dict(l=0,r=0,t=10,b=0)); st.plotly_chart(fig,width='stretch')
            st.caption('이 수치는 이벤트별 고유 사용자 수이며 순차 퍼널이 아닙니다.')
        with st.expander('계산된 전체 지표'): st.json(m)
        st.button('다음 · 이상 징후 확인 →',on_click=navigate,args=('Incident Center',))
    elif menu=='Incident Center':
        st.header('이상 징후 모니터링')
        st.caption('STEP 5 · 이전 기간과 비교한 신호입니다. 원인은 확인이 필요한 가설입니다.')
        incidents=detect(events,orders)
        if incidents.empty: st.info('표시할 이상 신호가 없습니다. 데이터와 비교 기간이 충분한지 확인하세요.')
        else:
            signals=incidents[incidents.incident_type!='insufficient_baseline']; st.metric('발견된 신호',len(signals),help='표본 부족 안내를 제외한 가설 신호 수입니다.')
            if signals.empty: st.info('비교 기간 또는 표본이 부족해 판단을 보류합니다.')
            for row in signals.head(5).to_dict('records'):
                with st.expander(f"{row['severity']} · {row['affected_date']} · {row['affected_scope']} — {row['incident_type']}"):
                    st.write('**발견 근거:** '+str(row['supporting_evidence'])); st.write('**가능한 원인 (가설):** '+str(row['possible_causes'])); st.write('**권장 조치:** '+str(row['recommended_actions']))
            st.dataframe(incidents,width='stretch',hide_index=True)
        st.button('다음 · 탐지 성능 확인 →',on_click=navigate,args=('Test Results',))
    elif menu=='Test Results':
        st.header('시스템 성능 평가'); st.caption('오류 유형별 이벤트 단위, 구매 누락은 거래 단위입니다. 유형별 수치는 합산하지 않습니다.')
        if results is None or 'manifest' not in st.session_state: st.info('오류 주입과 검증을 먼저 실행하세요.')
        else:
            manifest=st.session_state.manifest.copy()
            if not manifest.empty:
                manifest['_time']=manifest.original_value.map(lambda x:x.get('event_timestamp') if isinstance(x,dict) else None)
                manifest['_date']=manifest.original_value.map(lambda x:x.get('event_date') if isinstance(x,dict) else None)
                manifest,_=filter_period(manifest,'_time',start_date,end_date,'_date')
            evaluation=evaluate(manifest,results,events,orders)
            st.caption('현재 실험의 주입 정답과 검증 결과를 비교합니다. 경고는 확정 오류와 별도로 평가합니다.')
            candidates=evaluation[evaluation.configured_injections.gt(0)]; options=candidates.fault_type.tolist() if not candidates.empty else evaluation.fault_type.tolist()
            selected=st.selectbox('평가할 오류 유형',options); row=evaluation[evaluation.fault_type.eq(selected)].iloc[0]
            def show_value(value): return f'{value:.1%}' if pd.notna(value) else '판단 불가'
            a,b,c,d=st.columns(4); a.metric('Precision',show_value(row.precision),help='탐지한 것 중 실제 주입 오류의 비율입니다.'); b.metric('Recall',show_value(row.recall),help='주입 오류 중 탐지한 비율입니다.'); c.metric('F1 Score',show_value(row.f1),help='Precision과 Recall을 함께 고려한 값입니다.'); d.metric('False Positive Rate',show_value(row.fpr),help='정상 대상 중 오류로 표시된 비율입니다.')
            if row.status!='EVALUATED': st.warning('이 유형은 완전하게 평가할 수 없습니다. 정답 모집단과 판정 상태를 확인하세요.')
            else:
                matrix=[[row.TP,row.FN],[row.FP,row.TN]]
                if all(pd.notna(v) for line in matrix for v in line):
                    fig=go.Figure(data=go.Heatmap(z=matrix,x=['탐지','미탐지'],y=['실제 오류','정상'],text=[[f'TP {row.TP:.0f}',f'FN {row.FN:.0f}'],[f'FP {row.FP:.0f}',f'TN {row.TN:.0f}']],texttemplate='%{text}',colorscale='Blues',showscale=False)); fig.update_layout(height=260,margin=dict(l=5,r=5,t=10,b=10)); st.plotly_chart(fig,width='stretch')
            st.caption(f"현재 검증 시간: {st.session_state.duration:.3f}초 · 평가 단위: {row['unit']}")
            st.dataframe(evaluation,width='stretch',hide_index=True); st.download_button('평가 CSV 다운로드',evaluation.to_csv(index=False).encode('utf-8-sig'),'evaluation.csv')
            with st.expander('이전 처리 시간 측정 결과 보기'):
                st.caption('이전 실험 결과이며 현재 실행 시간과 다릅니다.')
                rows=[]
                for line in (ROOT/'docs'/'MEASUREMENT_RESULTS.txt').read_text(encoding='utf-8').splitlines():
                    match=re.search(r'BENCH customers=\d+ events=(\d+).*generate=([0-9.]+)s inject=([0-9.]+)s validate=([0-9.]+)s',line)
                    if match: rows.append({'이벤트 수':int(match[1]),'생성':float(match[2]),'주입':float(match[3]),'검증':float(match[4])})
                if rows:
                    previous=pd.DataFrame(rows).melt(id_vars='이벤트 수',var_name='단계',value_name='초'); fig=px.line(previous,x='이벤트 수',y='초',color='단계',markers=True,color_discrete_sequence=['#2563eb','#14b8a6','#f59e0b']); fig.update_layout(height=300,margin=dict(l=0,r=0,t=10,b=0)); fig.update_traces(hovertemplate='<b>%{fullData.name}</b><br>이벤트 수: %{x:,}건<br>시간: %{y:.4f}초<extra></extra>'); show_line_chart(fig,temporal=False)
                display_document(ROOT/'docs'/'TEST_REPORT.md')
