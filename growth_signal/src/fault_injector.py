"""정상 이벤트 사본에만 오류를 주입하고 정답 manifest를 별도로 반환한다."""
from copy import deepcopy
from datetime import datetime, timezone
import numpy as np
import pandas as pd

FAULTS = ['purchase_missing','purchase_duplicate','transaction_missing','unknown_transaction','event_typo','required_missing','type_error','price_error','quantity_error','value_error','currency_error','unknown_product','identity_missing','time_error','acquisition_missing','collection_outage']
PURCHASE = {'purchase_missing','purchase_duplicate','transaction_missing','unknown_transaction','price_error','quantity_error','value_error','currency_error','unknown_product'}


def inject_faults(events: pd.DataFrame, fault_types: list[str], rate: float, seed: int = 42, scope: dict | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """각 오류의 대상에서 비율만큼 선택하며 충돌과 실제 주입 건수를 manifest에 기록한다."""
    if not 0 <= rate <= 1 or any(f not in FAULTS for f in fault_types):
        raise ValueError('알 수 없는 오류 유형 또는 잘못된 주입률입니다.')
    rows=[deepcopy(row) for row in events.to_dict('records')]; rng=np.random.default_rng(seed); manifest=[]; scope=scope or {}
    timestamp=datetime.now(timezone.utc).isoformat()
    for fault in fault_types:
        candidates=[r for r in rows if (fault not in PURCHASE or r.get('event_name')=='purchase') and all(not v or (r.get('event_date','') >= v if k=='date_from' else r.get('event_date','') <= v if k=='date_to' else r.get(k)==v) for k,v in scope.items())]
        n=int(round(len(candidates)*rate)); chosen=rng.choice(len(candidates),size=n,replace=False) if n else []
        for index in chosen:
            row=candidates[int(index)]; before=deepcopy(row); affected=row.get('event_id'); tx=row.get('transaction_id')
            if fault in ('purchase_missing','collection_outage'):
                rows.remove(row); after=None
            elif fault=='purchase_duplicate':
                row=deepcopy(row); row['event_id']=f"DUP-{len(manifest)+1:08}-{affected}"; rows.append(row); affected=row['event_id']; after=deepcopy(row)
            else:
                if fault=='transaction_missing': row['transaction_id']=None
                elif fault=='unknown_transaction': row['transaction_id']='UNKNOWN-'+str(affected)
                elif fault=='event_typo': row['event_name']='puchase_typo'
                elif fault=='required_missing': row['session_id']=None
                elif fault=='type_error': row['event_params']='invalid'
                elif fault=='price_error': row['items'][0]['price']+=1000
                elif fault=='quantity_error': row['items'][0]['quantity']=0
                elif fault=='value_error': row['value']+=1000
                elif fault=='currency_error': row['currency']='USD'
                elif fault=='unknown_product': row['items'][0]['item_id']='UNKNOWN'
                elif fault=='identity_missing': row['user_pseudo_id']=None
                elif fault=='time_error': row['event_timestamp']='invalid'
                elif fault=='acquisition_missing': row['source']=None
                after=deepcopy(row)
            manifest.append({'injection_id':f'I{len(manifest)+1:08}','fault_type':fault,'affected_event_id':affected,'affected_transaction_id':tx,'original_value':before,'corrupted_value':after,'injection_timestamp':timestamp,'affected_scope':deepcopy(scope)})
    frame=pd.DataFrame(rows,columns=events.columns)
    if 'value' in frame: frame['value']=pd.Series([r.get('value') for r in rows],dtype=object)
    return frame, pd.DataFrame(manifest,columns=['injection_id','fault_type','affected_event_id','affected_transaction_id','original_value','corrupted_value','injection_timestamp','affected_scope'])
