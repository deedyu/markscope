"""입력 범위, 지표 의존성과 의사결정 근거를 제공하는 로컬 규칙 모듈."""
from pathlib import Path
from typing import Any
import pandas as pd
import yaml

CONFIG = Path(__file__).resolve().parents[1] / 'config'


def _config(name: str) -> dict:
    return yaml.safe_load((CONFIG / name).read_text(encoding='utf-8'))


def capabilities(events: pd.DataFrame, orders: pd.DataFrame | None = None, *, missing: list[str] | None = None, kind: str = 'event', source: str = '') -> dict[str, Any]:
    """원본에 실제로 포함된 필드와 자료의 한계를 보고한다. 추가 열은 추측하지 않는다."""
    missing = set(missing or [])
    fields = [c for c in events.columns if c not in missing and not events[c].isna().all()]
    dates = pd.to_datetime(events.get('event_date', pd.Series(dtype=str)), errors='coerce', utc=True).dropna()
    currencies = sorted(str(x) for x in events.get('currency', pd.Series(dtype=str)).dropna().unique())
    return {'source': source, 'grain': '집계' if kind == 'aggregate' else '이벤트', 'rows': len(events),
            'fields': fields, 'dtypes': {c: str(events[c].dtype) for c in fields}, 'identifiers': [c for c in ('event_id','user_pseudo_id','session_id','transaction_id') if c in fields], 'missing_columns': sorted(missing), 'date_start': str(dates.min().date()) if not dates.empty else None,
            'date_end': str(dates.max().date()) if not dates.empty else None, 'timezone': '입력 시각 정책 확인 필요',
            'currencies': currencies, 'ledger': orders is not None, 'products': False,
            'sources': ['events'] + (['orders'] if orders is not None else []),
            'null_rates': {c: float(events[c].isna().mean()) for c in fields if not isinstance(events[c].iloc[0], (list, dict))},
            'limits': ['동의, 환불·취소, 할인·세금·배송, 원장 완결성, 수집 지연은 별도 확인 필요', '광고비·광고 귀속과 실험 배정 정보는 현재 연결되지 않음']}


def dependency_map(findings: pd.DataFrame | None) -> pd.DataFrame:
    """규칙과 지표의 잠재적 관계를 표시하며 인과관계나 영향 금액을 확정하지 않는다."""
    metrics = _config('kpi_dependencies.yaml')['metrics']
    rows = []
    for mid, spec in metrics.items():
        matches = []
        if findings is not None and not findings.empty:
            selected = findings[findings.rule_id.isin(spec['dependent_rules']) & findings.status.isin(['FAIL', 'WARNING'])]
            matches = sorted(selected.rule_id.unique().tolist())
        rows.append({'metric_id': mid, **spec, 'related_findings': matches, 'scope': '관측 범위; 세그먼트별 확인 필요'})
    return pd.DataFrame(rows)


def decision_gates(capability: dict, findings: pd.DataFrame | None) -> pd.DataFrame:
    """증거가 부족하면 PROCEED를 반환하지 않으며 관련 규칙만 업무에 연결한다."""
    output = []
    for task, policy in _config('decision_policies.yaml')['tasks'].items():
        missing_fields = sorted(set(policy.get('fields', [])) - set(capability['fields']))
        missing_sources = sorted(set(policy.get('sources', [])) - set(capability['sources']))
        part = findings[findings.rule_id.isin(policy['rules']) & findings.status.isin(['FAIL', 'WARNING'])] if findings is not None and not findings.empty else pd.DataFrame()
        if capability['grain'] != '이벤트' or missing_fields or missing_sources:
            status = 'NOT_EVALUABLE'; reason = '필요한 이벤트 필드 또는 독립 자료가 부족합니다.'
        elif not part.empty and ((part.status == 'FAIL') & part.severity.isin(['CRITICAL', 'HIGH'])).any():
            status = 'HOLD'; reason = '관련 규칙에 심각한 위반이 관측되어 원인 확인 전 판단 보류를 권장합니다.'
        elif not part.empty:
            status = 'CAUTION'; reason = '관련 발견은 원인 확인 후 주의하여 해석하세요.'
        else:
            # 제공된 필드만으로 완전성·동의·수집 범위를 입증할 수 없다.
            status = 'CAUTION'; reason = '적용한 관련 규칙에서 발견이 없으나 수집 완전성과 기준정보는 확인되지 않았습니다.'
        output.append({'업무': task, '상태': status, '영향 지표': ', '.join(policy['metrics']), '관련 규칙': ', '.join(policy['rules']),
                       '판단 근거': reason, '추가 필요': ', '.join(missing_fields + missing_sources) or '수집 완결성, 동의 및 기간 정의',
                       '권장 조치': '원본과 기준정보를 확인한 후 담당자가 최종 판단', '범위': capability['grain']})
    return pd.DataFrame(output)


def prioritize(findings: pd.DataFrame | None) -> pd.DataFrame:
    """확인된 규칙 위반만 집계하며 경고와 사업상 실제 손실을 혼동하지 않는다."""
    columns = ['rule_id', 'priority', 'status', 'count', 'evidence', 'reason']
    if findings is None or findings.empty: return pd.DataFrame(columns=columns)
    issues = findings[findings.status.isin(['FAIL', 'WARNING'])]
    policy = _config('incident_policies.yaml'); rows = []
    for (rule, status), group in issues.groupby(['rule_id', 'status']):
        count = len(group)
        # 출력 행 수가 거래·고객 수라고 가정하지 않는다.
        severity = group.severity.iloc[0]
        unique = group.event_id.dropna().nunique() + group.loc[group.event_id.isna(), 'transaction_id'].dropna().nunique()
        priority = 'P0' if status == 'FAIL' and severity == 'CRITICAL' and unique >= policy['p0_min_confirmed_affected'] else ('P1' if status == 'FAIL' and severity in policy['p1_severities'] else 'P2')
        rows.append({'rule_id': rule, 'priority': priority, 'status': status, 'count': count,
                     'evidence': str(group.evidence.iloc[0]), 'reason': f'{severity} / 관측된 고유 이벤트·거래 {unique}개; 실제 손실과 원인 미확정'})
    return pd.DataFrame(rows, columns=columns).sort_values(['priority', 'count'], ascending=[True, False]).reset_index(drop=True)


def incident_report(row: dict, capability: dict, dependencies: pd.DataFrame, gates: pd.DataFrame) -> dict:
    """실제로 관측한 발견만 이용해 구조화된 담당자용 보고서를 생성한다."""
    rule = row['rule_id']
    related = dependencies[dependencies.related_findings.map(lambda ids: rule in ids)]
    impacted = gates[gates['관련 규칙'].str.contains(rule, regex=False)]
    return {'incident_id': f"LOCAL-{rule}", '발견 날짜': '현재 검사 시점', '데이터 출처': capability['source'],
            '분석 기간': f"{capability['date_start']} ~ {capability['date_end']}", '우선순위': row['priority'],
            '확인된 문제': f"{rule}: {row['count']}개 발견 행 ({row['status']})", '발견 근거': row['evidence'],
            '영향 가능 KPI': ', '.join(related.metric_name.tolist()) or '해당 관계 정의 없음',
            '영향 가능 업무': ', '.join(impacted['업무'].tolist()) or '관련 업무 정의 없음',
            '원인 가설': '수집, 변환, 범위 차이 가능성; 원인은 미확정',
            '확인되지 않은 사항': '수집 지연, 동의, 변경 이력, 거래 상태 및 원장 완결성',
            '필요한 추가 데이터': '원본 로그, 태그와 배포 이력, 비교 기간의 완결된 기준정보',
            '담당 부서 제안': '마케팅, 데이터 엔지니어, 개발자',
            '권장 점검 순서': '범위·시각·통화 확인 → 원본 및 태그 점검 → 수정 후 동일 범위 재검증',
            '해결 확인 기준': '동일 입력 범위에서 관련 위반 및 기준정보를 재검증', '재검증 결과': '미실행'}


def report_markdown(report: dict) -> str:
    """구조화 보고서를 다운로드 가능한 Markdown으로 변환한다."""
    return '# Incident Action Report\n\n' + '\n\n'.join(f'**{key}**: {value}' for key, value in report.items()) + '\n'
