"""주문 원장과 관측된 이벤트의 측정 차이를 계산한다."""
import pandas as pd


def ratio(n: float, d: float) -> float | None:
    """분모가 없으면 판단 불가를 반환한다."""
    return n/d if d else None


def analyze(events: pd.DataFrame, orders: pd.DataFrame) -> dict:
    """원시·거래 ID 중복 제거 구매와 원장을 비교한다."""
    if events.empty or 'event_name' not in events: events=pd.DataFrame(columns=['event_name','user_pseudo_id','session_id','transaction_id','value'])
    p=events[events.event_name.eq('purchase')].copy(); valid=p[p.transaction_id.notna() & p.transaction_id.ne('')]; dedup=valid.drop_duplicates('transaction_id'); numeric=pd.to_numeric(p.value,errors='coerce')
    revenue=int(numeric.sum()); ledger=int(pd.to_numeric(orders.get('order_value',pd.Series(dtype=float)),errors='coerce').sum()); count=len(orders); users=events.user_pseudo_id.nunique(); sessions=events.dropna(subset=['user_pseudo_id','session_id'])[['user_pseudo_id','session_id']].drop_duplicates().shape[0]; txset=set(valid.transaction_id)
    return {'users':users,'sessions':sessions,'view_users':events.loc[events.event_name.eq('view_item'),'user_pseudo_id'].nunique(),'cart_users':events.loc[events.event_name.eq('add_to_cart'),'user_pseudo_id'].nunique(),'checkout_users':events.loc[events.event_name.eq('begin_checkout'),'user_pseudo_id'].nunique(),'purchase_users':p.user_pseudo_id.nunique(),'orders':count,'purchase_events':len(p),'user_conversion':ratio(p.user_pseudo_id.nunique(),users),'session_conversion':ratio(p.dropna(subset=['user_pseudo_id','session_id'])[['user_pseudo_id','session_id']].drop_duplicates().shape[0],sessions),'ledger_revenue':ledger,'raw_revenue':revenue,'deduplicated_revenue':int(pd.to_numeric(dedup.value,errors='coerce').sum()),'ledger_aov':ratio(ledger,count),'event_aov':ratio(int(pd.to_numeric(dedup.value,errors='coerce').sum()),len(dedup)),'missing_order_rate':ratio(sum(x not in txset for x in orders.get('transaction_id',[])),count),'duplicate_rate':ratio(len(valid)-len(dedup),len(valid)),'revenue_error':revenue-ledger,'revenue_error_rate':ratio(revenue-ledger,ledger)}


def breakdown(events: pd.DataFrame, orders: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """구매 세션의 관측 차원으로 원장과 이벤트를 비교한다; 매핑 불가 항목은 별도 표기한다."""
    if dimension not in ('source','device_category'):
        raise ValueError('지원하지 않는 차원입니다.')
    cols=['dimension','ledger_revenue','event_revenue','difference']
    if events.empty or 'session_id' not in events or orders.empty: return pd.DataFrame(columns=cols)
    mapping=events[['user_pseudo_id','session_id',dimension]].dropna().drop_duplicates(['user_pseudo_id','session_id'])
    ledger=orders.assign(user_pseudo_id='anon-'+orders.user_id).merge(mapping,on=['user_pseudo_id','session_id'],how='left'); ledger[dimension]=ledger[dimension].fillna('알 수 없음')
    l=ledger.groupby(dimension).order_value.sum(); purchases=events[events.event_name.eq('purchase')].copy(); purchases[dimension]=purchases[dimension].fillna('알 수 없음'); purchases['value']=pd.to_numeric(purchases['value'],errors='coerce').fillna(0)
    e=purchases.groupby(dimension).value.sum(); result=pd.concat([l.rename('ledger_revenue'),e.rename('event_revenue')],axis=1).fillna(0); result['difference']=result.event_revenue-result.ledger_revenue
    return result.rename_axis('dimension').reset_index()
