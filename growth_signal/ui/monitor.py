"""원본별 자동 검사와 근거 중심의 통합 대시보드."""
import hashlib
from io import BytesIO
import pandas as pd
import plotly.express as px
import streamlit as st
from growth_signal.src.data_generator import SimulationConfig, generate_data
from growth_signal.src.data_loader import datalayer_to_events, load_public_csv
from growth_signal.src.monitoring import load_event_csv, load_orders_csv, inspect_data, volume_anomalies
from growth_signal.src.anomaly_detector import detect
from growth_signal.src.public_data_adapter import adapt_bigquery_json
from growth_signal.src.validator import summarize_rules
from growth_signal.src.decision_support import capabilities, decision_gates, dependency_map, prioritize
from growth_signal.ui.navigation import navigate


def build_report(events: pd.DataFrame, orders: pd.DataFrame | None, source: str, *, products=None, order_items=None, missing=None) -> dict:
    """하나의 데이터 출처에서만 검증 결과를 만든다."""
    report=inspect_data(events,orders,products,order_items)
    report.update({'source':source,'kind':'event','missing_columns':missing or [],'segment_incidents':None})
    # 내보내기에 없는 열은 값 누락과 구별한다. 원본 수집 오류로 단정할 수 없다.
    if missing:
        f=report['findings']; absent=set(missing)
        mask=(f.rule_id.eq('GS_REQUIRED') & f.evidence.isin(absent))
        mask |= f.rule_id.eq('GS_IDENTITY') & ('user_pseudo_id' in absent)
        mask |= f.rule_id.eq('GS_ACQUISITION') & bool({'source','medium'} & absent)
        mask |= f.rule_id.eq('GS_TX_MISSING') & ('transaction_id' in absent)
        mask |= f.rule_id.eq('GS_TIME') & ('event_timestamp' in absent)
        f.loc[mask,'status']='NOT_APPLICABLE'
        f.loc[mask,'evidence'] += ' · 입력에서 열을 제공하지 않아 실제 수집 누락은 판단 불가'
        report['rules']=summarize_rules(f,events,orders,products)
    # 파일 범위, 수집 완료, 동의 및 거래 상태를 입증하지 않은 원장 대조는 확정하지 않는다.
    if orders is not None and not source.startswith('시연'):
        mask=report['findings'].rule_id.isin(['GS_ORDER_EVENT_MISSING','GS_UNKNOWN_ORDER'])
        report['findings'].loc[mask & report['findings'].status.eq('FAIL'),'status']='WARNING'
        report['findings'].loc[mask,'evidence'] += ' · 파일 완결성, 수집 지연 및 거래 상태 미확인'
        # 합계 규칙은 항목과 원장 비교를 함께 보고하므로 금액 정의 미확인 시 원인 확정을 보류한다.
        amounts=report['findings'].rule_id.eq('GS_VALUE') & report['findings'].evidence.str.contains('ledger=|원장 금액=',regex=True,na=False)
        amounts &= report['findings'].status.eq('FAIL')
        report['findings'].loc[amounts,'status']='WARNING'
        report['findings'].loc[amounts,'severity']='MEDIUM'
        report['findings'].loc[amounts,'evidence'] += ' · 세금·배송·할인·환불 및 금액 정의 미확인'
        report['rules']=summarize_rules(report['findings'],events,orders,products)
    if source == 'BigQuery 중첩 JSON':
        # Export는 KRW 정수 전용 프로젝트와 자료형/스키마가 다르다.
        f=report['findings']
        unsupported=f.rule_id.isin(['GS_CURRENCY','GS_VALUE','GS_PRODUCT_MISMATCH']) | (f.rule_id.eq('GS_TYPE') & f.evidence.isin(['value','item.price'])) | (f.rule_id.eq('GS_REQUIRED') & f.evidence.str.startswith('items.',na=False))
        f.loc[unsupported,'status']='NOT_APPLICABLE'
        f.loc[unsupported,'evidence'] += ' · GA4 Export와 내부 KRW 스키마 차이로 판단 불가'
        report['rules']=summarize_rules(f,events,orders,products)
    # 기존 세그먼트 탐지기의 ID 결합 규칙을 검증할 수 있을 때만 호출한다.
    if orders is not None and not orders.empty:
        keys=set(events[['user_pseudo_id','session_id']].dropna().itertuples(index=False,name=None))
        expected={('anon-'+str(row.user_id),row.session_id) for row in orders.itertuples()}
        valid_dates=pd.to_datetime(events.event_date,errors='coerce',utc=True).notna().all()
        if expected.issubset(keys) and valid_dates:
            report['segment_incidents']=detect(events,orders)
    return report


def demo() -> None:
    """오류를 주입하지 않은 시연 데이터를 별도로 선택한다."""
    with st.spinner('시연용 데이터를 만들고 자동 점검하고 있습니다...'):
        data=generate_data(SimulationConfig())
        st.session_state.monitor=build_report(data['events'],data['orders'],'시연용 가상 데이터',products=data['products'],order_items=data['order_items'])
    st.session_state.pop('monitor_upload_token',None)
    st.session_state['monitor_upload_generation']=st.session_state.get('monitor_upload_generation',0)+1
    navigate('Dashboard')


def import_page() -> None:
    """파일을 선택하는 즉시 검증한다. 원장은 선택 사항이다."""
    st.header('데이터 가져오기')
    st.write('이벤트 파일을 선택하면 오류 유형을 정하지 않아도 자동으로 품질과 변화 패턴을 검사합니다.')
    st.info('파일은 현재 세션에서만 사용됩니다. 독립 주문 원장이 없으면 구매 누락과 매출 오차를 확정하지 않습니다.')
    kind=st.selectbox('입력 형식',['프로젝트 이벤트 CSV','공개 GA4 이벤트 CSV','공개 일별 집계 CSV','테스트 dataLayer JSON','BigQuery 중첩 JSON'])
    generation=st.session_state.get('monitor_upload_generation',0)
    event_file=st.file_uploader('이벤트 또는 집계 파일',type=['json','jsonl'] if kind in ('테스트 dataLayer JSON','BigQuery 중첩 JSON') else ['csv'],key=f'monitor_events_{generation}')
    order_file=st.file_uploader('주문 원장 CSV (선택 · 프로젝트 형식 · KRW)',type=['csv'],key=f'monitor_orders_{generation}') if kind=='프로젝트 이벤트 CSV' else None
    with st.expander('필요한 파일 형식 보기'):
        st.write('이벤트 CSV: event_name 및 event_timestamp 또는 event_date 필수. 품질 검사는 event_id, session_id, items 등 제공된 필드를 사용합니다. items와 event_params는 JSON 문자열입니다.')
        st.write('공개 일별 집계 CSV: event_date, event_name, device_category, events, users. 집계 파일에는 원시 이벤트 검증과 주문 대조를 적용하지 않습니다.')
        st.write('BigQuery 중첩 JSON: event_name, event_timestamp(UTC 마이크로초), event_params 배열 및 선택적 ecommerce, device, items 객체. GA 수신 시각이며 원래 속성 시간대 날짜는 보존합니다. 실제 쿼리는 별도 실행하세요.')
        st.write('선택적 원장: transaction_id, user_id, session_id, order_timestamp, currency, order_value. 동일 기간의 완결된 주문 원장인지 직접 확인하세요.')
    if event_file is not None:
        if event_file.name.lower().endswith('.csv'):
            try:
                headers=set(pd.read_csv(BytesIO(event_file.getvalue()),nrows=0).columns)
                if {'event_date','event_name','device_category','events','users'} <= headers:
                    st.caption('파일 형식 추천: 공개 일별 집계 CSV · 최종 형식은 위에서 선택하세요.')
                elif 'event_name' in headers and ({'event_date','event_timestamp'} & headers):
                    st.caption('파일 형식 추천: 이벤트 CSV · 출처와 상세 형식을 위에서 선택하세요.')
            except (ValueError,UnicodeError,pd.errors.EmptyDataError,pd.errors.ParserError):
                st.caption('헤더를 읽을 수 없습니다. 파일 인코딩과 CSV 형식을 확인하세요.')
        content=event_file.getvalue(); order_bytes=order_file.getvalue() if order_file else None
        token=hashlib.sha256(kind.encode()+b'\0'+content+b'\0'+(order_bytes or b'')).hexdigest()
        if token!=st.session_state.get('monitor_upload_token'):
            st.session_state.pop('monitor',None)
            try:
                with st.spinner('데이터를 읽고 자동으로 점검하고 있습니다...'):
                    if kind=='공개 일별 집계 CSV':
                        frame,_=load_public_csv(content,'일별 집계')
                        report={'source':'공개 일별 집계 CSV','kind':'aggregate','events':frame,'orders':None,'findings':None,'rules':None,'anomalies':volume_anomalies(frame,count_column='events'),'impact':None,'missing_columns':[]}
                    else:
                        if kind=='BigQuery 중첩 JSON':
                            events=adapt_bigquery_json(content)
                            missing=[c for c in events if events[c].isna().all()]
                        elif kind=='테스트 dataLayer JSON':
                            events=datalayer_to_events(content)
                            missing=[name for name in ('user_pseudo_id','session_id','device_category') if events[name].isna().all()]
                        else: events,missing=load_event_csv(content)
                        orders=load_orders_csv(order_bytes) if order_bytes else None
                        report=build_report(events,orders,kind,missing=missing)
                    report['filename']=event_file.name
                    report['original_bytes']=content  # 업로드 원본은 표준화 결과와 분리해 세션에 보존
                    st.session_state.monitor=report; st.session_state.monitor_upload_token=token
            except (ValueError,TypeError,KeyError) as exc:
                st.error(f'입력 형식을 확인해 주세요: {exc}'); st.session_state.pop('monitor_upload_token',None)
        if 'monitor' in st.session_state and st.session_state.get('monitor_upload_token')==token:
            st.success('자동 점검이 완료되었습니다. 통합 대시보드에서 결과를 확인하세요.')
            st.button('통합 대시보드 보기 →',on_click=navigate,args=('Dashboard',),type='primary')
    else:
        st.caption('파일을 선택하면 자동 검사가 시작됩니다.')
    public_file=__import__('pathlib').Path(__file__).resolve().parents[1]/'data/public/ga4_daily_events_92days.csv'
    if public_file.exists():
        st.divider(); st.subheader('제공된 GA4 공개 집계 CSV')
        st.caption('사용자가 제공한 과거 난독화 샘플 CSV입니다. BigQuery 원본 쿼리와 출처는 별도 검증하지 않았습니다. 독립 주문 원장이 없습니다.')
        if st.button('제공된 공개 집계 데이터 불러오기'):
            content=public_file.read_bytes(); frame,_=load_public_csv(content,'일별 집계')
            st.session_state.monitor={'source':'사용자 제공 GA4 공개 집계 CSV · 출처 미검증','kind':'aggregate','events':frame,'orders':None,'findings':None,'rules':None,'anomalies':volume_anomalies(frame,count_column='events'),'impact':None,'missing_columns':[],'filename':public_file.name,'original_bytes':content}
            st.session_state.monitor_upload_token=hashlib.sha256(content).hexdigest()
            st.session_state['monitor_upload_generation']=st.session_state.get('monitor_upload_generation',0)+1
            navigate('Dashboard'); st.rerun()
    st.divider(); st.subheader('시연용 데이터로 살펴보기')
    st.caption('실제 수집 자료가 아닙니다. 정상 가상 데이터를 생성하며 오류를 주입하지 않습니다.')
    if st.button('시연용 데이터 불러오기'):
        demo(); st.rerun()


def dashboard() -> None:
    """검사 사실, 가설 및 불확실성을 분리해 표시한다."""
    st.header('데이터 상태 대시보드')
    st.write('업로드한 데이터의 품질, 이전 기간과 다른 신호, 확인해야 할 영향을 한곳에서 살펴봅니다.')
    report=st.session_state.get('monitor')
    if report is None:
        st.info('아직 검사할 데이터가 없습니다. 파일을 가져오거나 시연용 데이터를 선택해 주세요.')
        st.button('데이터 가져오기 →',on_click=navigate,args=('Import',),type='primary')
        st.caption('오류 유형을 미리 선택할 필요가 없습니다. Research Lab은 검증 목적의 별도 실험 공간입니다.')
        return
    source=report['source']; events=report['events']; findings=report['findings']; anomalies=report['anomalies']; orders=report['orders']
    st.caption(f'현재 데이터: {source}'+(f" · {report['filename']}" if report.get('filename') else ''))
    if source.startswith('시연'): st.info('시연용 가상 데이터입니다. 실제 수집 데이터가 아닙니다.')
    elif source.startswith('공개'): st.info('공개 데이터는 별도 원장이 없으며 난독화 또는 누락이 있을 수 있습니다.')
    else: st.info('업로드 데이터는 현재 세션에서만 분석합니다. 원장 대조는 파일의 기간과 완결성을 전제로 합니다.')
    issues=findings[findings.status.isin(['FAIL','WARNING'])] if findings is not None else None
    cols=st.columns(4); cols[0].metric('입력 행',f'{len(events):,}')
    cols[1].metric('규칙 발견',f'{len(issues):,}' if issues is not None else '판단 불가',help='원시 이벤트가 아닌 집계는 개별 이벤트 규칙 검사를 적용하지 않습니다.')
    cols[2].metric('변화 신호',len(anomalies),help='이전 관측일 중앙값 대비 급변입니다. 오류나 장애로 확정하지 않습니다.')
    cols[3].metric('주문 원장','제공됨' if orders is not None else '없음')
    cap=capabilities(events,orders,missing=report.get('missing_columns'),kind=report['kind'],source=source)
    gates=decision_gates(cap,findings); priorities=prioritize(findings); deps=dependency_map(findings)
    st.subheader('분석 범위와 의사결정')
    st.write(f"분석 기간: {cap['date_start']} ~ {cap['date_end']} · {cap['grain']} 단위 · 시간대: {cap['timezone']}")
    st.write('판단 보류 권장 업무:', ', '.join(gates.loc[gates['상태'].eq('HOLD'),'업무']) or '관련 근거에서 없음')
    st.write('평가 불가 업무:', ', '.join(gates.loc[gates['상태'].eq('NOT_EVALUABLE'),'업무']) or '없음')
    affected=deps[deps.related_findings.map(bool)]
    st.write('영향 가능 KPI:', ', '.join(affected.metric_name.tolist()) or '관련 규칙 발견 없음')
    if not priorities.empty: st.write('우선 대응:', priorities.iloc[0]['priority'], priorities.iloc[0]['rule_id'])
    st.caption('수집 범위, 동의, 거래 상태와 매출의 정의는 별도 확인이 필요합니다. 점수보다 관련 업무의 위험을 함께 확인하세요.')
    if report.get('missing_columns'):
        st.warning('입력에 없는 내부 필드: '+', '.join(report['missing_columns'])+'. 입력 형식의 차이일 수 있으며 수집 오류를 확정하지 않습니다. event_id는 로컬 식별자를 부여하고 event_date는 시각에서 도출할 수 있습니다.')
    st.subheader('1 · 확인된 사실과 발견 근거')
    if issues is None: st.info('집계 데이터이므로 이벤트 단위 스키마 검사와 원장 대조는 판단 불가입니다.')
    elif issues.empty: st.success('적용한 규칙에서 확인된 발견이 없습니다. 모든 오류가 없다는 뜻은 아닙니다.')
    else:
        st.caption('FAIL/WARNING은 프로젝트 내부 정책과 대조한 결과입니다. GA4의 공식 판정이 아닙니다.')
        if issues.rule_id.eq('GS_EVENT_NAME').any(): st.caption('정의되지 않은 이벤트는 프로젝트 스키마 범위 밖이라는 뜻이며, GA4에서 허용되지 않는다는 뜻은 아닙니다.')
        st.dataframe(issues,width='stretch',hide_index=True)
        details=issues.reset_index(drop=True)
        selected=st.selectbox('발견된 문제의 근거 확인',range(len(details)),format_func=lambda i: f"{details.iloc[i]['rule_id']} · {details.iloc[i]['error']}")
        item=details.iloc[selected]
        with st.container(border=True):
            st.write('**관측된 사실:** '+str(item['evidence']))
            if isinstance(item['event_id'],str):
                evidence_rows=events[events.event_id.eq(item['event_id'])]
                if not evidence_rows.empty:
                    st.caption('해당 이벤트의 가져온 값'); st.dataframe(evidence_rows,hide_index=True,width='stretch')
            st.write('**원인 가설:** 수집 설정, 데이터 변환 또는 입력 범위 차이일 수 있습니다. 원인은 확인되지 않았습니다.')
            st.write('**추가 확인 데이터:** 원본 이벤트, 태그·파이프라인 변경 이력, 동의 설정과 수집 지연')
            st.write('**권장 대응:** '+str(item['recommended_action']))
        st.download_button('발견 근거 CSV 다운로드',issues.to_csv(index=False).encode('utf-8-sig'),'findings.csv')
    if report['rules'] is not None:
        with st.expander('규칙별 적용 및 판단 불가 상태'): st.dataframe(report['rules'],hide_index=True,width='stretch')
    st.subheader('2 · 이전 데이터와 다른 이상 징후')
    st.caption('각 이벤트의 이전 최대 7개 관측일 중앙값과 비교합니다. 이전 관측일 3개 이상이고 중앙값이 5건 이상일 때 절반 미만 또는 2배 초과를 표시합니다. 누락된 날짜를 0건으로 가정하지 않습니다.')
    if anomalies.empty: st.info('기준을 충족한 급변 신호가 없습니다. 비교 자료가 부족하거나 탐지하지 못한 오류가 있을 수 있습니다.')
    else:
        st.dataframe(anomalies[['date','event_name','observed','baseline','change_ratio','evidence']],hide_index=True,width='stretch')
    st.subheader('3 · 원인 가설, 추가 확인 및 권장 조치')
    if anomalies.empty and (issues is None or issues.empty):
        st.info('현재 표시할 가설이 없습니다. 데이터 범위와 비교 기간을 확인하세요.')
    if not anomalies.empty:
        for row in anomalies.head(5).to_dict('records'):
            with st.expander(f"{row['date']} · {row['event_name']} · 관측 신호"):
                st.write('**확인된 사실:** '+row['evidence'])
                st.write('**원인 가설:** '+row['hypothesis'])
                st.write('**추가 확인 데이터:** '+row['needed_data'])
                st.write('**권장 대응:** '+row['action'])
        st.caption('위 원인은 가능한 설명이며 실제 기술 장애나 비즈니스 변화로 확정되지 않았습니다.')
    if issues is not None and not issues.empty:
        st.write('**규칙 발견의 추가 확인:** 이벤트 원본, 태그 변경 이력, 수집 동의와 지연 여부 및 적용 기준을 확인하세요.')
        st.write('**권장 대응:** 발견 근거별로 재현한 뒤 태그·파이프라인을 점검하고 같은 기간의 원장과 다시 대조하세요. 원인은 아직 확인되지 않았습니다.')
    segments=report.get('segment_incidents')
    if segments is not None:
        st.subheader('기기·채널별 신호')
        st.caption('사용자·세션 연결이 확인된 경우 기존 원장 기반 탐지기를 적용합니다. 원인은 가설입니다.')
        relevant=segments[segments.incident_type.ne('insufficient_baseline')]
        if relevant.empty: st.info('조건을 충족한 세그먼트 신호가 없거나 표본이 부족합니다.')
        else: st.dataframe(relevant,width='stretch',hide_index=True)
    elif orders is not None:
        st.caption('원장과 이벤트의 사용자·세션 매핑이 확인되지 않아 기기·채널 대조는 판단 보류합니다.')
    st.subheader('4 · 비즈니스 영향')
    if orders is None:
        st.info('독립 주문 원장이 없어 실제 구매 누락 및 매출 측정 오차는 판단할 수 없습니다.')
    else:
        purchases=events[events.event_name.eq('purchase')]
        values=pd.to_numeric(purchases.value,errors='coerce') if not purchases.empty else pd.Series(dtype=float)
        valid=(purchases.empty or (values.notna().all() and (values>=0).all() and (values%1==0).all() and purchases.currency.eq('KRW').fillna(False).all()))
        if not valid: st.warning('구매 금액 또는 통화가 불완전해 매출 오차를 계산하지 않습니다. 원본 금액·통화를 확인하세요.')
        else:
            impact=report['impact']; a,b,c=st.columns(3)
            a.metric('주문 원장 매출',f"₩{impact['ledger_revenue']:,}"); b.metric('관측 구매 이벤트 매출',f"₩{impact['raw_revenue']:,}"); c.metric('기록 차이',f"₩{impact['revenue_error']:,}")
            st.caption('이는 같은 기간·완결된 원장을 가정한 기록 차이이며 실제 매출 손실을 의미하지 않습니다. 수집 지연과 원장 범위를 확인하세요.')
    st.caption('검사는 관측 가능한 규칙과 통계적 변화만 다룹니다. 탐지하지 못한 오류가 존재할 수 있습니다.')
    st.button('다른 데이터 가져오기',on_click=navigate,args=('Import',))
