"""기간 선택, 공개 CSV 및 로컬 dataLayer 로그의 명시적 변환."""
from datetime import date, timedelta
from io import BytesIO
import json
import pandas as pd
import numpy as np

CSV_SCHEMAS = {
    '일별 집계': {'event_date','event_name','events','users','device_category'},
    '이벤트별 집계': {'event_name','events','users'},
    'Looker 집계': {'event_date','event_name','device_category','event_count','distinct_users'},
    '원시 이벤트': {'event_date','event_name','user_pseudo_id'},
    '구매 품질': {'transaction_id','purchase_events','missing_revenue','missing_items','amount_mismatch'},
    '구매 필수 필드': {'purchase_events','missing_transaction_id','missing_currency'},
    '최초 유입': {'first_source','first_medium','users','purchase_events'},
    '관측 세션 유입': {'source','medium','observed_session_keys'},
    '기기 전환': {'device_category','users','purchase_users','user_conversion'},
    '순차 퍼널': {'view_users','cart_users','checkout_users','purchase_users'},
    '시계열 신호': {'event_date','purchases','previous_mean','prior_days','relative_to_previous'},
}


def filter_period(frame: pd.DataFrame, column: str, start: date, end: date, fallback: str | None = None) -> tuple[pd.DataFrame, int]:
    """UTC의 양끝 날짜를 포함한다. 유효하지 않은 시각은 fallback 날짜를 사용한다."""
    if start > end: raise ValueError('시작일은 종료일보다 늦을 수 없습니다.')
    if column not in frame.columns: raise ValueError(f'시간 필드가 없습니다: {column}')
    times=pd.to_datetime(frame[column],utc=True,errors='coerce')
    if fallback and fallback in frame.columns:
        times=times.fillna(pd.to_datetime(frame[fallback],utc=True,errors='coerce'))
    lo=pd.Timestamp(start,tz='UTC'); hi=pd.Timestamp(end+timedelta(days=1),tz='UTC')
    mask=(times>=lo)&(times<hi)
    return frame.loc[mask].copy(), int(times.isna().sum())


def load_public_csv(content: bytes, kind: str) -> tuple[pd.DataFrame, dict]:
    """지원된 SQL 집계나 명시적 원시 이벤트 CSV를 읽고 단순 관측 통계를 반환한다."""
    if kind not in CSV_SCHEMAS: raise ValueError('지원하지 않는 CSV 유형입니다.')
    try: frame=pd.read_csv(BytesIO(content),dtype={'event_date':'string'})
    except (pd.errors.EmptyDataError,pd.errors.ParserError,UnicodeError) as exc: raise ValueError('비어 있거나 읽을 수 없는 CSV입니다.') from exc
    missing=CSV_SCHEMAS[kind]-set(frame.columns)
    if missing: raise ValueError('필수 열 누락: '+', '.join(sorted(missing)))
    if frame.empty: raise ValueError('데이터 행이 없습니다.')
    for column in ('events','users','event_count','distinct_users','purchase_events','missing_revenue','missing_items','amount_mismatch','missing_transaction_id','missing_currency','observed_session_keys','purchase_users','user_conversion','view_users','cart_users','checkout_users','purchases','previous_mean','prior_days','relative_to_previous'):
        if column in frame:
            parsed=pd.to_numeric(frame[column],errors='coerce')
            if (frame[column].notna() & parsed.isna()).any() or (parsed.dropna()<0).any() or not np.isfinite(parsed.dropna()).all(): raise ValueError(f'{column}은 음수가 아닌 숫자여야 합니다.')
            frame[column]=parsed
    # 집계의 고유 사용자 수는 행 사이에 중복될 수 있어 합산하지 않는다.
    summary={'데이터 유형':'원시 이벤트' if kind=='원시 이벤트' else '집계 결과','행 수':len(frame),'결측 셀':int(frame.isna().sum().sum()),'원장 대조':'판단 불가'}
    if kind=='원시 이벤트': summary.update({'이벤트 행':len(frame),'관측 사용자':int(frame.user_pseudo_id.nunique())})
    return frame, summary


def datalayer_to_events(content: bytes) -> pd.DataFrame:
    """로컬 demo의 JSON 배열을 내부 스키마로 변환한다. 없는 신원·시각은 null이다."""
    try: records=json.loads(content.decode('utf-8'))
    except (UnicodeError,json.JSONDecodeError) as exc: raise ValueError('유효한 JSON이 아닙니다.') from exc
    if not isinstance(records,list): raise ValueError('dataLayer 로그는 JSON 배열이어야 합니다.')
    rows=[]
    for index,entry in enumerate(records):
        if not isinstance(entry,dict): raise ValueError(f'{index+1}번째 항목은 객체여야 합니다.')
        if not entry.get('event') or entry['event']=='gtm.js': continue
        ecommerce=entry.get('ecommerce')
        if ecommerce is None: continue
        if not isinstance(ecommerce,dict): raise ValueError(f'{index+1}번째 ecommerce는 객체여야 합니다.')
        timestamp=entry.get('event_timestamp'); parsed=pd.to_datetime(timestamp,utc=True,errors='coerce') if isinstance(timestamp,str) else pd.NaT
        timestamp=parsed.strftime('%Y-%m-%dT%H:%M:%SZ') if not pd.isna(parsed) else None
        rows.append({'event_id':f'import-{index+1:06}', 'event_name':entry['event'], 'event_timestamp':timestamp, 'event_date':timestamp[:10] if timestamp else None, 'user_pseudo_id':entry.get('user_pseudo_id'), 'session_id':entry.get('session_id'), 'source':entry.get('source'), 'medium':entry.get('medium'), 'device_category':entry.get('device_category'), 'transaction_id':ecommerce.get('transaction_id'), 'currency':ecommerce.get('currency'), 'value':ecommerce.get('value'), 'items':ecommerce.get('items',[]), 'event_params':{'import_origin':'local_datalayer'}})
    if not rows: raise ValueError('가져올 이커머스 이벤트가 없습니다.')
    result=pd.DataFrame(rows); result['value']=pd.Series([r['value'] for r in rows],dtype=object)
    return result
