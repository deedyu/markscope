"""manifest를 사용하지 않는 독립적인 이벤트 및 원장 검증."""
import json
from pathlib import Path
from datetime import datetime
from collections import Counter
from numbers import Integral
import pandas as pd
import yaml

ROOT=Path(__file__).resolve().parents[1]


def validate(events: pd.DataFrame, orders: pd.DataFrame | None = None, products: pd.DataFrame | None = None, order_items: pd.DataFrame | None = None) -> pd.DataFrame:
    """문제와 판단 불가를 구조화해 반환한다. 주문 원장은 대조 기간에 완결됐다고 가정한다."""
    schema=json.loads((ROOT/'config/event_schema.json').read_text()); rules={r['rule_id']:r for r in yaml.safe_load((ROOT/'config/validation_rules.yaml').read_text())['rules']}
    results=[]; ordermap={} if orders is None or 'transaction_id' not in orders else {r['transaction_id']:r for r in orders.to_dict('records')}; prodmap={} if products is None or 'product_id' not in products else {r['product_id']:r for r in products.to_dict('records')}
    itemmap={}
    if order_items is not None and {'transaction_id','product_id','unit_price','quantity'}.issubset(order_items.columns):
        for entry in order_items.to_dict('records'):
            itemmap.setdefault(entry['transaction_id'],[]).append((entry['product_id'],entry['unit_price'],entry['quantity']))
    rows=events.to_dict('records'); purchases=[r for r in rows if r.get('event_name')=='purchase']; counts=Counter(r.get('transaction_id') for r in purchases if isinstance(r.get('transaction_id'),str) and r.get('transaction_id'))
    def emit(code,row,evidence,status=None):
        rule=rules['GS_'+code]; review=rule['severity']=='review'; results.append({'rule_id':rule['rule_id'],'event_id':row.get('event_id'), 'transaction_id':row.get('transaction_id'),'status':status or ('WARNING' if review else 'FAIL'),'severity':('CRITICAL' if code in ('ORDER_EVENT_MISSING','TX_DUPLICATE','VALUE') else 'MEDIUM' if review else 'HIGH'),'error':rule['error_message'],'evidence':str(evidence),'kpi':rule['business_impact'],'recommended_action':'수집 설정과 기준 데이터를 확인하세요.'})
    def missing(v):
        if v is None or v is pd.NA: return True
        if isinstance(v,str): return not v.strip()
        return bool(pd.isna(v)) if pd.api.types.is_scalar(v) else False
    for r in rows:
        name=r.get('event_name'); name=name if isinstance(name,str) else None
        if name not in schema['events']: emit('EVENT_NAME',r,name)
        required=[k for k,v in schema['common_fields'].items() if v['required']]+schema['events'].get(name,{}).get('required_fields',[])
        for field in set(required):
            if missing(r.get(field)) or (field=='items' and schema['events'].get(name,{}).get('items_min',0)>0 and r.get(field)==[]): emit('REQUIRED',r,field)
        for field, spec in schema['common_fields'].items():
            value=r.get(field); typ=spec['type'].split(' ')[0].split('|')[0]; types={'string':str,'integer':Integral,'array':list,'object':dict}
            if not missing(value) and (not isinstance(value,types[typ]) or (typ=='integer' and isinstance(value,bool))): emit('TYPE',r,field)
        if missing(r.get('user_pseudo_id')): emit('IDENTITY',r,'user_pseudo_id')
        if missing(r.get('source')) or missing(r.get('medium')): emit('ACQUISITION',r,'source/medium')
        try:
            t=datetime.strptime(r.get('event_timestamp',''),'%Y-%m-%dT%H:%M:%SZ')
            if t.date().isoformat()!=r.get('event_date'): raise ValueError('date mismatch')
        except (ValueError,TypeError): emit('TIME',r,'UTC 시각 또는 날짜 형식')
        if not missing(r.get('value')) and (missing(r.get('currency')) or r.get('currency')!='KRW'): emit('CURRENCY',r,r.get('currency'))
        items=r.get('items') if isinstance(r.get('items'),list) else []
        for item in items:
            if not isinstance(item,dict): emit('TYPE',r,'item'); continue
            for field in schema['item_fields']:
                if missing(item.get(field)): emit('REQUIRED',r,'items.'+field)
            for field in ('item_id','item_name','item_category'):
                if not missing(item.get(field)) and not isinstance(item[field],str): emit('TYPE',r,'items.'+field)
            q=item.get('quantity'); price=item.get('price')
            if not isinstance(q,Integral) or isinstance(q,bool) or q<=0: emit('QUANTITY',r,q)
            if not isinstance(price,Integral) or isinstance(price,bool) or price<0: emit('TYPE',r,'item.price')
            if products is not None:
                item_id=item.get('item_id')
                prod=prodmap.get(item_id) if isinstance(item_id,str) else None
                if prod is None or item.get('item_name')!=prod.get('product_name') or item.get('item_category')!=prod.get('category'): emit('PRODUCT_MISMATCH',r,item.get('item_id'))
        if name=='purchase':
            tx=r.get('transaction_id')
            if not isinstance(tx,str): tx=None
            if missing(tx): emit('TX_MISSING',r,'transaction_id')
            elif counts.get(tx,0)>1: emit('TX_DUPLICATE',r,f'{counts[tx]}건')
            if not missing(tx) and orders is not None and tx not in ordermap: emit('UNKNOWN_ORDER',r,tx)
            if not items:
                emit('VALUE',r,'상품 항목이 없어 상품 합계 판단 불가',status='NOT_APPLICABLE')
                if tx in ordermap and not missing(r.get('value')) and r.get('value')!=ordermap[tx]['order_value']:
                    emit('VALUE',r,f"이벤트 금액={r.get('value')}, 원장 금액={ordermap[tx]['order_value']}")
            else:
                try:
                    total=sum(i['price']*i['quantity'] for i in items)
                    if missing(r.get('value')) or r.get('value')!=total or (tx in ordermap and r.get('value')!=ordermap[tx]['order_value']): emit('VALUE',r,f"event={r.get('value')}, items={total}, ledger={ordermap.get(tx,{}).get('order_value')}")
                except (TypeError,KeyError): emit('VALUE',r,'상품 금액 계산 불가',status='NOT_APPLICABLE')
            if tx in itemmap:
                try:
                    observed_items=Counter((item['item_id'],item['price'],item['quantity']) for item in items)
                    if observed_items != Counter(itemmap[tx]): emit('VALUE',r,'주문 상세와 상품·구매 단가·수량 불일치')
                except (KeyError,TypeError): emit('VALUE',r,'주문 상세 대조 불가')
    if orders is not None:
        for tx in ordermap.keys()-counts.keys(): emit('ORDER_EVENT_MISSING',{'transaction_id':tx},'해당 거래 ID로 연결되는 구매 이벤트가 없음; 거래 ID 누락 또는 수집 지연 가능')
    else: emit('ORDER_EVENT_MISSING',{},'주문 원장 없음',status='NOT_APPLICABLE')
    if products is None: emit('PRODUCT_MISMATCH',{},'상품 기준정보 없음',status='NOT_APPLICABLE')
    return pd.DataFrame(results,columns=['rule_id','event_id','transaction_id','status','severity','error','evidence','kpi','recommended_action'])


def summarize_rules(results: pd.DataFrame, events: pd.DataFrame, orders: pd.DataFrame | None = None, products: pd.DataFrame | None = None) -> pd.DataFrame:
    """규칙별 상태를 반환한다. 미적용·판단 불가를 PASS로 간주하지 않는다."""
    rules=yaml.safe_load((ROOT/'config/validation_rules.yaml').read_text())['rules']; output=[]
    for rule in rules:
        rid=rule['rule_id']; part=results[results.rule_id.eq(rid)] if not results.empty else results
        statuses=set(part.status) if not part.empty else set()
        if rid=='GS_TIME_ORDER' or (rid in ('GS_UNKNOWN_ORDER','GS_ORDER_EVENT_MISSING') and orders is None) or (rid=='GS_PRODUCT_MISMATCH' and products is None): status='NOT_APPLICABLE'
        elif 'FAIL' in statuses: status='FAIL'
        elif 'WARNING' in statuses: status='WARNING'
        elif 'NOT_APPLICABLE' in statuses: status='NOT_APPLICABLE'
        elif events.empty and (orders is None or orders.empty): status='NOT_APPLICABLE'
        elif rule['applicable_events']=='commerce' and not events.get('event_name',pd.Series(dtype=str)).isin(['view_item_list','select_item','view_item','add_to_cart','view_cart','remove_from_cart','begin_checkout','purchase']).any(): status='NOT_APPLICABLE'
        elif rule['applicable_events']=='purchase' and not (events.get('event_name',pd.Series(dtype=str))=='purchase').any() and rid!='GS_ORDER_EVENT_MISSING': status='NOT_APPLICABLE'
        else: status='PASS'
        output.append({'rule_id':rid,'status':status,'findings':len(part)})
    return pd.DataFrame(output)
