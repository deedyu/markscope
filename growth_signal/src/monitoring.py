"""업로드 자료를 정규화하고 정답 없는 자동 점검을 수행한다."""
from io import BytesIO
import json
import pandas as pd
from growth_signal.src.validator import validate, summarize_rules
from growth_signal.src.impact_analyzer import analyze

EVENT_FIELDS=['event_id','event_name','event_timestamp','event_date','user_pseudo_id','session_id','source','medium','device_category','transaction_id','currency','value','items','event_params']
ORDER_FIELDS=['transaction_id','user_id','session_id','order_timestamp','currency','order_value']


def load_event_csv(content: bytes) -> tuple[pd.DataFrame,list[str]]:
    """프로젝트 또는 평탄한 공개 이벤트 CSV를 읽는다. 제공되지 않은 값은 채우지 않는다."""
    try: frame=pd.read_csv(BytesIO(content),dtype=object)
    except (pd.errors.EmptyDataError,pd.errors.ParserError,UnicodeError) as exc: raise ValueError('CSV 파일이 비어 있거나 읽을 수 없습니다.') from exc
    if frame.empty: raise ValueError('이벤트 행이 없습니다.')
    if ({'events','event_count'} & set(frame.columns)) and 'event_timestamp' not in frame.columns:
        raise ValueError('집계 건수 열이 감지되었습니다. 원시 이벤트가 아닌 공개 일별 집계 형식을 선택하세요.')
    if 'event_name' not in frame or not ({'event_timestamp','event_date'} & set(frame.columns)):
        raise ValueError('event_name과 event_timestamp 또는 event_date 열이 필요합니다.')
    missing=[c for c in EVENT_FIELDS if c not in frame]
    for field in missing: frame[field]=None
    frame=frame.where(pd.notna(frame),None)
    if 'event_id' in missing:
        frame['event_id']=[f'local-import-{i+1:08}' for i in range(len(frame))]
    if 'event_date' in missing and 'event_timestamp' not in missing:
        derived=pd.to_datetime(frame['event_timestamp'],errors='coerce',utc=True)
        frame['event_date']=derived.dt.strftime('%Y-%m-%d').where(derived.notna(),None)
    dates=frame['event_date'].astype('string').str.replace(r'^(\d{4})(\d{2})(\d{2})$',r'\1-\2-\3',regex=True)
    frame['event_date']=dates.where(dates.notna(),None)
    def decode(value):
        if not isinstance(value,str): return value
        try: return json.loads(value)
        except (ValueError,TypeError): return value
    for field in ('items','event_params'):
        frame[field]=frame[field].map(decode)
    def number(value):
        if value is None: return None
        try:
            text=str(value).strip()
            return int(text) if text and text.lstrip('-').isdigit() else value
        except (ValueError,TypeError): return value
    frame['value']=pd.Series([number(v) for v in frame['value']],dtype=object)
    return frame[EVENT_FIELDS],missing


def load_orders_csv(content: bytes) -> pd.DataFrame:
    """완결된 KRW 주문 원장의 필수 열과 금액을 확인한다."""
    try: orders=pd.read_csv(BytesIO(content),dtype=object)
    except (pd.errors.EmptyDataError,pd.errors.ParserError,UnicodeError) as exc: raise ValueError('주문 CSV를 읽을 수 없습니다.') from exc
    missing=set(ORDER_FIELDS)-set(orders.columns)
    if missing: raise ValueError('주문 원장 필수 열 누락: '+', '.join(sorted(missing)))
    if orders.empty or orders[ORDER_FIELDS].isna().any().any(): raise ValueError('주문 원장이 비었거나 필수 값이 없습니다.')
    if orders.transaction_id.astype(str).str.strip().eq('').any() or orders.transaction_id.duplicated().any(): raise ValueError('거래 ID는 비어 있지 않은 고유 값이어야 합니다.')
    values=pd.to_numeric(orders.order_value,errors='coerce')
    if values.isna().any() or (values<0).any() or (values%1!=0).any() or not orders.currency.eq('KRW').all(): raise ValueError('주문 금액은 음수가 아닌 정수 KRW여야 합니다.')
    if pd.to_datetime(orders.order_timestamp,errors='coerce',utc=True).isna().any(): raise ValueError('주문 시각을 해석할 수 없습니다.')
    orders['order_value']=values.astype('int64')
    return orders[ORDER_FIELDS]


def volume_anomalies(events: pd.DataFrame, *, date_column: str='event_date', count_column: str | None=None, min_days: int=3, min_baseline: float=5) -> pd.DataFrame:
    """알려지지 않은 이벤트도 이전 관측일 중앙값 대비 급변을 신호로 표시한다.

    존재하지 않는 날짜를 0으로 채우지 않는다. 현재·미래는 기준선에 포함하지 않는다.
    """
    columns=['event_name','date','observed','baseline','change_ratio','evidence','hypothesis','needed_data','action']
    if events.empty or not {date_column,'event_name'} <= set(events): return pd.DataFrame(columns=columns)
    frame=events.copy(); raw=frame[date_column].astype('string').str.replace(r'^(\d{4})(\d{2})(\d{2})$',r'\1-\2-\3',regex=True)
    frame['_date']=pd.to_datetime(raw,errors='coerce',utc=True).dt.strftime('%Y-%m-%d')
    frame=frame.dropna(subset=['_date','event_name'])
    if count_column:
        if count_column not in frame: return pd.DataFrame(columns=columns)
        frame['_count']=pd.to_numeric(frame[count_column],errors='coerce')
        frame=frame.dropna(subset=['_count'])
    else: frame['_count']=1
    daily=frame.groupby(['event_name','_date'],dropna=True)['_count'].sum().reset_index().sort_values(['event_name','_date'])
    output=[]
    for name,group in daily.groupby('event_name'):
        previous=[]
        for row in group.itertuples(index=False,name=None):
            _,day,value=row; baseline=float(pd.Series(previous[-7:]).median()) if len(previous)>=min_days else None
            if baseline is not None and baseline>=min_baseline and (value < baseline*.5 or value > baseline*2):
                output.append({'event_name':str(name),'date':day,'observed':float(value),'baseline':baseline,'change_ratio':float(value/baseline-1),'evidence':f'이전 최대 7개 관측일 중앙값 {baseline:g}, 현재 {value:g}','hypothesis':'실제 행동 변화 또는 수집·배포 변화 가능성','needed_data':'수집 범위, 배포 이력, 유입량 및 독립 기준 데이터','action':'수집 완료 여부와 태그·배포 이력을 확인','classification':'관측된 이상 신호'})
            previous.append(value)
    return pd.DataFrame(output,columns=columns+['classification'])


def inspect_data(events: pd.DataFrame, orders: pd.DataFrame | None=None, products: pd.DataFrame | None=None, order_items: pd.DataFrame | None=None) -> dict:
    """검증·이상 징후·원장 영향 결과를 한 번에 반환한다. manifest는 받지 않는다."""
    if events.empty: raise ValueError('검사할 이벤트가 없습니다.')
    findings=validate(events,orders,products,order_items)
    purchases=events[events.event_name.eq('purchase')]
    amounts=pd.to_numeric(purchases.value,errors='coerce')
    comparable=purchases.empty or (amounts.notna().all() and (amounts>=0).all() and (amounts%1==0).all() and purchases.currency.eq('KRW').fillna(False).all())
    impact=analyze(events,orders) if orders is not None and comparable else None
    return {'events':events,'orders':orders,'findings':findings,'rules':summarize_rules(findings,events,orders,products),'anomalies':volume_anomalies(events),'impact':impact}
