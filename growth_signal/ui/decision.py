"""Workspace의 입력 가능 범위와 의사결정 지원 화면."""
import streamlit as st
from growth_signal.src.decision_support import capabilities, dependency_map, decision_gates, prioritize, incident_report, report_markdown
from growth_signal.ui.navigation import navigate
from growth_signal.src.health_score import score


def show(page: str) -> None:
    """현재 모니터 데이터만 사용하며 연구 실험 결과와 혼합하지 않는다."""
    report = st.session_state.get('monitor')
    if report is None:
        st.info('분석할 데이터가 없습니다. 지원되는 파일을 가져오거나 시연용 데이터를 선택하세요.')
        st.button('데이터 가져오기', on_click=navigate, args=('Import',))
        return
    cap = capabilities(report['events'], report.get('orders'), missing=report.get('missing_columns'), kind=report['kind'], source=report['source'])
    findings = report.get('findings'); deps = dependency_map(findings); gates = decision_gates(cap, findings); priorities = prioritize(findings)
    st.caption(f"데이터 출처: {cap['source']} · 기간: {cap['date_start']} ~ {cap['date_end']} · 단위: {cap['grain']}")
    if page == 'Capability':
        st.header('데이터 연결 및 분석 범위')
        st.write(f"입력 {cap['rows']:,}행 · 통화 {', '.join(cap['currencies']) or '미상'} · 시간대: {cap['timezone']}")
        st.write('제공된 필드:', ', '.join(cap['fields']))
        st.write('자료형:', cap['dtypes'])
        st.write('제공된 식별자:', ', '.join(cap['identifiers']) or '없음')
        st.write('결측률:', cap['null_rates'])
        st.warning('독립 원장, 광고비, 귀속, 실험 배정과 수집 완결성의 제공 여부에 따라 분석이 제한됩니다.')
        st.dataframe(gates[['업무', '상태', '추가 필요']], hide_index=True, width='stretch')
    elif page == 'WorkspaceQuality':
        st.header('데이터 품질 진단')
        if findings is None: st.info('집계 데이터는 개별 이벤트 규칙을 평가할 수 없습니다.')
        else:
            st.caption('프로젝트 규칙에 대한 발견이며 공식 GA4 점수가 아닙니다. 수집 범위 밖 오류는 확인할 수 없습니다.')
            summary=report['rules']; counts=summary.status.value_counts()
            health=score(findings,len(report['events']),len(report['orders']) if report.get('orders') is not None else 0,summary)
            st.write('평가 규칙:', int((~summary.status.isin(['NOT_APPLICABLE','NOT_EVALUABLE'])).sum()), '· 평가 불가:', int(summary.status.isin(['NOT_APPLICABLE','NOT_EVALUABLE']).sum()), '· Critical:', health['critical_count'])
            if cap['missing_columns']:
                st.info('입력 필드가 부족해 종합 품질 점수를 표시하지 않습니다. 규칙별 적용 범위를 확인하세요.')
            else:
                st.metric('프로젝트 자체 품질 점수', f"{health['score']:.1f}" if health['score'] is not None else '평가 불가', help='영역별 영향 단위 비율의 동일 가중 평균입니다. 평가 불가 영역은 제외하며 모든 데이터의 정확성을 보장하지 않습니다.')
                st.dataframe(health['areas'], width='stretch')
            st.dataframe(summary, hide_index=True, width='stretch')
            st.dataframe(findings, hide_index=True, width='stretch')
            st.download_button('검증 결과 다운로드', findings.to_csv(index=False).encode('utf-8-sig'), 'findings.csv')
    elif page == 'WorkspaceDiagnosis':
        st.header('이상 징후 및 원인 분석')
        st.caption('통계적 변화는 장애 확정이 아닙니다. 프로모션·요일·배포·수집 지연을 별도로 확인하세요.')
        if report['anomalies'].empty: st.info('조건에 맞는 변화가 없거나 비교 표본이 부족합니다.')
        else: st.dataframe(report['anomalies'], hide_index=True, width='stretch')
        st.subheader('규칙 위반 대응 우선순위'); st.dataframe(priorities, hide_index=True, width='stretch')
        st.write('**확인 필요:** 동의, 수집 완료 시점, 프로모션 및 배포 이력. **원인 가설:** 실제 행동 또는 데이터 수집 변화.')
    elif page == 'KPI':
        st.header('KPI 영향 분석')
        st.caption('규칙과 지표의 잠재적 의존 관계입니다. 전체 매출이 실제로 잘못됐다는 뜻이 아닙니다.')
        st.dataframe(deps, hide_index=True, width='stretch')
        st.info('광고비·광고 귀속 매출이 없으면 ROAS를, 신규 고객 및 획득 비용 정의가 없으면 CAC를 산출하지 않습니다.')
    elif page == 'Decision':
        st.header('의사결정 안전장치')
        st.caption('PROCEED도 정확성이나 전략 성공을 보장하지 않습니다. 최종 결정은 담당자가 합니다.')
        st.dataframe(gates, hide_index=True, width='stretch')
    elif page == 'Reports':
        st.header('장애 대응 보고서')
        if priorities.empty: st.info('보고서를 만들 수 있는 규칙 발견이 없습니다. 통계 신호는 이상 징후 화면에서 확인하세요.')
        else:
            index = st.selectbox('관측된 발견 선택', range(len(priorities)), format_func=lambda i: f"{priorities.iloc[i]['priority']} · {priorities.iloc[i]['rule_id']}")
            result = incident_report(priorities.iloc[index].to_dict(), cap, deps, gates)
            markdown = report_markdown(result); st.markdown(markdown)
            st.download_button('보고서 Markdown 다운로드', markdown, 'incident-report.md', mime='text/markdown')
