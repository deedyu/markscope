"""주입 정답과 검증 결과를 단위별로 비교한다. 검증기는 이 모듈을 호출하지 않는다."""
import pandas as pd

FAULT_RULE={'purchase_missing':'GS_ORDER_EVENT_MISSING','purchase_duplicate':'GS_TX_DUPLICATE','transaction_missing':'GS_TX_MISSING','unknown_transaction':'GS_UNKNOWN_ORDER','event_typo':'GS_EVENT_NAME','required_missing':'GS_REQUIRED','type_error':'GS_TYPE','price_error':'GS_VALUE','quantity_error':'GS_QUANTITY','value_error':'GS_VALUE','currency_error':'GS_CURRENCY','unknown_product':'GS_PRODUCT_MISMATCH','identity_missing':'GS_IDENTITY','time_error':'GS_TIME','acquisition_missing':'GS_ACQUISITION','collection_outage':None}
REVIEW={'unknown_transaction','unknown_product','identity_missing','acquisition_missing'}


def evaluate(manifest: pd.DataFrame, results: pd.DataFrame, events: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    """최종 상태에 남은 주입을 평가한다. 중복은 거래 단위, 필드 오류는 이벤트 단위다.

    제거·덮어쓰기된 주입은 inactive로 별도 기록한다. 같은 규칙을 공유하는 복합 오류는
    해당 규칙이 관련 오류를 확인했는지의 평가이며 원인 구분 성능은 아니다.
    """
    output=[]; by_id={r['event_id']:r for r in events.to_dict('records')} if 'event_id' in events else {}
    records=manifest.to_dict('records') if not manifest.empty else []
    lineage={}
    for record in records:
        before=record.get('original_value')
        tx=before.get('transaction_id') if isinstance(before,dict) else None
        if isinstance(tx,str) and tx: lineage.setdefault(record.get('affected_event_id'),tx)
    observed_transactions={row.get('transaction_id') for row in by_id.values() if row.get('event_name')=='purchase' and isinstance(row.get('transaction_id'),str) and row.get('transaction_id')}
    fields={'transaction_missing':'transaction_id','unknown_transaction':'transaction_id','event_typo':'event_name','required_missing':'session_id','type_error':'event_params','price_error':'items','quantity_error':'items','value_error':'value','currency_error':'currency','unknown_product':'items','identity_missing':'user_pseudo_id','time_error':'event_timestamp','acquisition_missing':'source'}
    def same(a, b):
        def missing(value): return value is None or (pd.api.types.is_scalar(value) and bool(pd.isna(value)))
        if missing(a): return missing(b)
        if missing(b): return False
        return a==b
    for fault,rule in FAULT_RULE.items():
        entries=[r for r in records if r['fault_type']==fault]; transaction_unit=fault in ('purchase_missing','purchase_duplicate'); key='transaction_id' if transaction_unit else 'event_id'
        if fault=='collection_outage':
            output.append({'fault_type':fault,'rule_id':None,'unit':'scope','status':'NOT_EVALUABLE','configured_injections':len(entries),'active':None,'inactive':None,'TP':None,'FP':None,'FN':None,'TN':None,'precision':None,'recall':None,'f1':None,'fpr':None,'detection_class':'not_evaluable'}); continue
        truth=set(); inactive=0; unresolved=0
        for entry in entries:
            eid=entry['affected_event_id']; current=by_id.get(eid); tx=entry['affected_transaction_id']
            if fault=='purchase_missing':
                if not isinstance(tx,str) or not tx: tx=lineage.get(eid)
                if not tx:
                    unresolved+=1
                    continue
                active=tx not in observed_transactions
            elif fault=='purchase_duplicate': active=current is not None and current.get('event_name')=='purchase' and current.get('transaction_id')==tx
            else:
                field=fields[fault]; before=entry['original_value']; after=entry['corrupted_value']
                if field=='items' and current is not None:
                    item_field={'price_error':'price','quantity_error':'quantity','unknown_product':'item_id'}[fault]
                    def item_values(record): return [x.get(item_field) for x in record.get('items',[]) if isinstance(x,dict)]
                    active=same(item_values(current),item_values(after)) and not same(item_values(current),item_values(before))
                else: active=current is not None and same(current.get(field),after.get(field)) and not same(current.get(field),before.get(field))
            if active: truth.add(tx if transaction_unit else eid)
            else: inactive+=1
        expected_status='WARNING' if fault in REVIEW else 'FAIL'
        observed=set(results.loc[(results.rule_id==rule)&results.status.eq(expected_status),key].dropna()) if not results.empty else set()
        purchase_faults={'transaction_missing','unknown_transaction','price_error','quantity_error','value_error','currency_error','unknown_product'}
        if transaction_unit and 'transaction_id' in orders:
            universe=set(orders.transaction_id.dropna())
        elif fault in purchase_faults:
            universe={eid for eid,row in by_id.items() if row.get('event_name')=='purchase'}
        else:
            universe=set(by_id)
        universe |= truth | observed
        tp=len(truth & observed); fp=len(observed-truth); fn=len(truth-observed); tn=len(universe-(truth|observed))
        precision=tp/(tp+fp) if tp+fp else None; recall=tp/(tp+fn) if tp+fn else None
        f1=(2*precision*recall/(precision+recall) if precision+recall else 0.0) if precision is not None and recall is not None else None
        fpr=fp/(fp+tn) if fp+tn else None
        # 미식별 정답이 있으면 FP·TN과 그 비율은 계산할 수 없다.
        if unresolved: fp=tn=precision=recall=f1=fpr=None
        output.append({'fault_type':fault,'rule_id':rule,'unit':'transaction' if transaction_unit else 'event','status':'PARTIALLY_EVALUABLE' if unresolved else 'EVALUATED','unresolved':unresolved,'configured_injections':len(entries),'active':len(truth),'inactive':inactive,'TP':tp,'FP':fp,'FN':fn,'TN':tn,'precision':precision,'recall':recall,'f1':f1,'fpr':fpr,'detection_class':expected_status})
    return pd.DataFrame(output)
