"""이전 기간만 이용하는 일별·세그먼트별 설명 가능한 이상 진단."""
from pathlib import Path
import pandas as pd
import yaml

CONFIG=Path(__file__).resolve().parents[1]/'config/incident_config.yaml'
COLUMNS=['incident_id','incident_type','affected_date','detected_at','affected_scope','severity','observed_value','baseline_value','supporting_evidence','possible_causes','recommended_actions','evidence_level']


def detect(events: pd.DataFrame, orders: pd.DataFrame, min_days: int | None = None) -> pd.DataFrame:
    """주문과 관측 이벤트를 날짜·기기·채널로 대조한다. 결측 세그먼트는 미상으로 표시한다."""
    if orders is None or orders.empty or 'order_timestamp' not in orders: return pd.DataFrame(columns=COLUMNS)
    cfg=yaml.safe_load(CONFIG.read_text()); cfg['min_baseline_days']=min_days or cfg['min_baseline_days']
    ev=events.copy(); ledger=orders.copy(); ledger['day']=ledger.order_timestamp.str[:10]
    if ev.empty: return pd.DataFrame(columns=COLUMNS)
    ev['day']=ev.event_date; ev['source']=ev.source.fillna('알 수 없음'); ev['device_category']=ev.device_category.fillna('알 수 없음')
    mapping=ev[['user_pseudo_id','session_id','source','device_category']].dropna(subset=['user_pseudo_id','session_id']).drop_duplicates(['user_pseudo_id','session_id'])
    ledger['user_pseudo_id']='anon-'+ledger.user_id
    ledger=ledger.merge(mapping,on=['user_pseudo_id','session_id'],how='left')
    for field in ['source','device_category']: ledger[field]=ledger[field].fillna('알 수 없음')
    all_dates=pd.date_range(min(ledger.day.min(),ev.day.min()),max(ledger.day.max(),ev.day.max()),freq='D').strftime('%Y-%m-%d')
    results=[]
    for dims in [[],['device_category'],['source'],['device_category','source']]:
        scopes=[()] if not dims else list({tuple(row) for row in pd.concat([ledger[dims],ev[dims]],ignore_index=True).itertuples(index=False,name=None)})
        for scope in sorted(scopes):
            l=ledger; e=ev
            for field,value in zip(dims,scope): l=l[l[field].eq(value)]; e=e[e[field].eq(value)]
            p=e[e.event_name.eq('purchase')].copy(); p['amount']=pd.to_numeric(p.value,errors='coerce').fillna(0)
            lg=l.groupby('day').agg(orders=('transaction_id','size'),ledger=('order_value','sum'))
            p['valid_tx']=p.transaction_id.notna() & p.transaction_id.ne('')
            eg=p.groupby('day').agg(purchases=('event_id','size'),revenue=('amount','sum'),unique_tx=('transaction_id','nunique'),valid_txs=('valid_tx','sum'))
            missing_fields=e.assign(missing=e[['user_pseudo_id','session_id']].isna().any(axis=1)).groupby('day').missing.mean().rename('missing_fields')
            daily=lg.join(eg,how='outer').join(missing_fields,how='outer').reindex(all_dates).fillna(0)
            for i,(day,row) in enumerate(daily.iterrows()):
                prev=daily.iloc[max(0,i-cfg['window_days']):i]; scope_text=', '.join(f'{k}={v}' for k,v in zip(dims,scope)) or '전체'
                def add(kind,obs,base,evidence,severity='HIGH'):
                    results.append({'incident_id':f'INC{len(results)+1:05}','incident_type':kind,'affected_date':day,'detected_at':day,'affected_scope':scope_text,'severity':severity,'observed_value':float(obs),'baseline_value':float(base) if base is not None else None,'supporting_evidence':evidence,'possible_causes':'수집 지연, 태그 오류 또는 실제 수요 변화 가능성','recommended_actions':'대조 기간, 주문 원장 및 태그 배포를 확인','evidence_level':'가설'})
                if len(prev)<cfg['min_baseline_days']:
                    if i==0: add('insufficient_baseline',row.orders,None,'이전 비교 기간 부족','LOW')
                    continue
                baseline_l=prev.ledger.median(); baseline_e=prev.revenue.median()
                ledger_drop=baseline_l>0 and row.ledger<baseline_l*cfg['drop_ratio']; event_drop=baseline_e>0 and row.revenue<baseline_e*cfg['drop_ratio']
                if max(row.orders,prev.orders.median())>=cfg['min_orders']:
                    gap=(row.revenue-row.ledger)/row.ledger if row.ledger else None
                    duplicate=max(0,row.valid_txs-row.unique_tx)/row.valid_txs if row.valid_txs else 0
                    missing_rate=max(0,(row.orders-row.unique_tx)/row.orders) if row.orders else None
                    if missing_rate is not None and missing_rate > cfg['revenue_gap_ratio']: add('purchase_missing_rate',missing_rate,0,'주문 수 대비 관측 거래 ID 부족; 기간 및 세그먼트 매핑 확인')
                    if row.missing_fields > cfg['missing_parameter_ratio']: add('parameter_missing_rate',row.missing_fields,0,'사용자 또는 세션 식별자 결측 비율')
                    if duplicate>=cfg['duplicate_ratio']: add('duplicate_overcount',duplicate,0,f'구매 {row.purchases:g}건, 유효 거래 ID {row.valid_txs:g}건 중 고유 {row.unique_tx:g}개')
                    if ledger_drop and event_drop: add('combined_drop_with_gap' if gap is not None and gap < -cfg['revenue_gap_ratio'] else 'ledger_and_event_drop',row.revenue,baseline_e,f'원장 {row.ledger:g}, 과거 중앙값 {baseline_l:g}; 이벤트 {row.revenue:g}')
                    elif event_drop and not ledger_drop: add('event_only_drop',row.revenue,baseline_e,f'원장 {row.ledger:g}, 과거 중앙값 {baseline_l:g}; 이벤트 {row.revenue:g}')
                    if gap is not None and abs(gap)>cfg['revenue_gap_ratio']: add('revenue_gap',gap,0,f'원장 {row.ledger:g}, 이벤트 {row.revenue:g}')
    return pd.DataFrame(results,columns=COLUMNS)
