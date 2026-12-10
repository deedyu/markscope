"""프로젝트 자체 정의의 데이터 신뢰성 점수."""
import pandas as pd

AREAS={'완전성':['GS_REQUIRED','GS_TX_MISSING','GS_IDENTITY','GS_ACQUISITION'],'유일성':['GS_TX_DUPLICATE'],'유효성':['GS_EVENT_NAME','GS_TYPE','GS_QUANTITY','GS_CURRENCY','GS_TIME'],'일관성':['GS_VALUE','GS_PRODUCT_MISMATCH'],'원장 대조':['GS_ORDER_EVENT_MISSING','GS_UNKNOWN_ORDER']}


def score(results: pd.DataFrame, event_count: int, order_count: int, rule_summary: pd.DataFrame | None = None) -> dict:
    """영역별 중복 없는 영향 단위/대상 단위 비율의 보수적인 지표를 산출한다."""
    details={}
    for area, rules in AREAS.items():
        denominator=order_count if area=='원장 대조' else event_count
        if rule_summary is not None:
            applicable=rule_summary[rule_summary.rule_id.isin(rules) & ~rule_summary.status.isin(['NOT_APPLICABLE','NOT_EVALUABLE'])]
            if applicable.empty: denominator=0
            rules=applicable.rule_id.tolist()
        subset=results[(results.rule_id.isin(rules)) & (results.status.isin(['FAIL','WARNING']))] if not results.empty else results
        if denominator:
            units=set()
            for r in subset.to_dict('records'):
                units.add(r.get('transaction_id') if area=='원장 대조' and r.get('transaction_id') else r.get('event_id'))
            units.discard(None); affected=min(len(units),denominator)
            details[area]={'score':100*(1-affected/denominator),'affected':affected,'denominator':denominator,'findings':len(subset)}
        else: details[area]={'score':None,'affected':0,'denominator':0,'findings':len(subset)}
    applicable=[d['score'] for d in details.values() if d['score'] is not None]
    return {'score':sum(applicable)/len(applicable) if applicable else None,'areas':details,'critical':bool(not results.empty and ((results.severity == 'CRITICAL') & (results.status == 'FAIL')).any()), 'critical_count':int(((results.severity == 'CRITICAL') & (results.status == 'FAIL')).sum()) if not results.empty else 0}
