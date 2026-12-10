"""가상 구매 누락이 A/B 측정 전환율에 미치는 영향."""
import numpy as np
import pandas as pd


def simulate_ab(size_per_group: int = 1000, conversion_a: float = .1, conversion_b: float = .11, missing_b: float = .2, seed: int = 42) -> pd.DataFrame:
    """독립 베르누이 가정의 교육용 실험이며 실제 고객 실험이나 통계 검정이 아니다."""
    if size_per_group < 1 or any(not 0 <= x <= 1 for x in (conversion_a,conversion_b,missing_b)):
        raise ValueError('표본 수는 양수, 확률은 0~1이어야 합니다.')
    rng=np.random.default_rng(seed); rows=[]
    for group,p,missing in [('A',conversion_a,0),('B',conversion_b,missing_b)]:
        actual=rng.random(size_per_group)<p; observed=actual & (rng.random(size_per_group)>=missing)
        rows.append({'group':group,'users':size_per_group,'true_purchases':int(actual.sum()),'observed_purchases':int(observed.sum()),'true_conversion':float(actual.mean()),'observed_conversion':float(observed.mean()),'configured_missing_rate':missing})
    return pd.DataFrame(rows)


def assess_ab(result: pd.DataFrame, expected_a: float | None = None) -> dict:
    """독립 비율의 Wald 95% 구간·양측 z 검정과 선택적 SRM을 계산한다.

    할당 비율은 명시적으로 주어진 경우에만 검사하며, 작거나 극단적인 표본에서는
    정규 근사를 사용하지 않는다. 반복 검정, 편향 및 추적 누락을 교정하지 않는다.
    """
    import math
    if len(result) != 2 or not {'users', 'observed_purchases'} <= set(result):
        raise ValueError('두 그룹의 배정 수와 관측 구매 수가 필요합니다.')
    n1, n2 = (int(x) for x in result['users'])
    x1, x2 = (int(x) for x in result['observed_purchases'])
    if n1 <= 0 or n2 <= 0 or not 0 <= x1 <= n1 or not 0 <= x2 <= n2:
        raise ValueError('표본 수와 구매 수를 확인하세요.')
    p1, p2 = x1/n1, x2/n2; delta = p2-p1
    out = {'difference': delta, 'relative_change': (delta/p1 if p1 else None), 'ci_95': None, 'p_value': None, 'srm_p_value': None,
           'interpretation': '가상 자료의 정규 근사 검정이며 반복 확인과 계측 편향을 보정하지 않습니다.'}
    if min(x1, n1-x1, x2, n2-x2) >= 5:
        se = math.sqrt(p1*(1-p1)/n1+p2*(1-p2)/n2)
        pooled=(x1+x2)/(n1+n2); pooled_se=math.sqrt(pooled*(1-pooled)*(1/n1+1/n2))
        out['ci_95'] = (delta-1.96*se, delta+1.96*se)
        out['p_value'] = math.erfc(abs(delta/pooled_se)/math.sqrt(2)) if pooled_se else None
    if expected_a is not None:
        if not 0 < expected_a < 1: raise ValueError('기대 배정 비율은 0과 1 사이여야 합니다.')
        e1=(n1+n2)*expected_a; e2=(n1+n2)*(1-expected_a)
        if min(e1,e2) >= 5:
            chi=(n1-e1)**2/e1+(n2-e2)**2/e2
            out['srm_p_value']=math.erfc(math.sqrt(chi/2))
    return out
