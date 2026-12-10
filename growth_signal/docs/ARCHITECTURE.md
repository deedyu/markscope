# 구조와 계산 기준

`generate_data(config)`는 `products`, `users`, `orders`, `order_items`, `events` DataFrame 사전을 반환한다. `inject_faults(events, fault_types, rate, seed, scope)`는 원본 사본을 변경하고 별도의 손상 이벤트와 manifest를 반환한다. `validate(events, orders, products, order_items)`는 manifest를 읽지 않고 발견 행을 DataFrame으로 반환한다. `summarize_rules`는 규칙별 PASS, FAIL, WARNING, NOT_APPLICABLE을 표시한다. 원장·상품이 없거나 시간 순서를 판단할 수 없으면 정상으로 표시하지 않는다. 이 두 결과는 JSON 변환 가능하며 추후 Growth Flow의 작업과 Growth Copilot의 도구 입력으로 사용할 수 있다. 두 후속 프로젝트 자체는 구현하지 않았다.

구매 누락·중복·금액 불일치 FAIL은 이 프로젝트에서 Critical로 분류한다. 수집 완료와 원장 완결이 대조의 전제다. 사용자의 동의나 수집 지연이 원인일 수 있는 사용자 식별자·유입·상품 기준 불일치는 WARNING이다. 시간 순서 규칙은 수집 시각 및 인과 관계를 알 수 없어 NOT_APPLICABLE이다. Critical은 공식 GA4 분류가 아니다.

Health Score는 5개 영역별 `100 × (1 − 영향 단위/대상 단위)`의 동일 가중 평균이다. 원장 대조는 거래 수, 나머지는 이벤트 수를 분모로 한다. 중복 발견은 영역 내 동일 단위를 한 번만 세며 분모 0인 영역은 제외한다. WARNING도 점수에 포함한다. 원장에 없는 거래를 원장 수로 나누는 한계가 있어 상한을 둔다. 평균과 별도로 Critical 건수를 표시한다. 공식 인증 점수가 아니다.

세션 전환율의 분모와 분자는 `(user_pseudo_id, session_id)` 고유 조합이다. 누락된 사용자 또는 세션 ID는 제외된다. 원장 금액은 상품 총액, 원시 이벤트는 관측 구매 합, 중복 제거는 거래 ID가 있는 첫 구매만 합산한다. 이벤트별 사용자 수는 순차 퍼널이 아니다. 세그먼트의 주문은 이벤트 세션의 기기와 출처에 연결하며 세션 전체가 없으면 알 수 없음으로 둔다. 실제 손실이 아닌 측정 차이다.

진단은 `incident_config.yaml`의 이전 최대 7일 중앙값, 최소 3일·주문 3건, 급감 비율 0.5와 매출 차이 0.2를 사용한다. 현재·미래 날짜는 기준선에 포함하지 않는다. 기기·채널·교차 세그먼트와 표본 부족을 표시한다. 거래 수 차이는 실제 거래 집합 대사가 아닌 근사 신호이고, 빈 세션은 올바른 세그먼트로 매핑할 수 없다. 원인은 가설이다.

평가에서 구매 누락·중복은 거래, 나머지 필드 오류는 이벤트 단위다. 해당 유형의 정답과 해당 규칙의 결과를 비교하며 WARNING과 FAIL은 분리한다. 제거되거나 덮어쓴 주입은 inactive로 분리한다. 같은 규칙을 공유하는 복합 오류는 근본 원인 식별 정확도가 아니다. 수집 장애 전체는 관측되지 않은 이벤트의 전체 모집단을 원장만으로 알 수 없어 NOT_EVALUABLE이다. 비율의 분모가 0이면 판단 불가다. TN의 모집단은 구매 전용 오류에 관측된 구매 이벤트, 거래 단위는 원장 거래, 그 외는 관측 이벤트를 사용한다. 다른 오류로 이벤트 이름이 변한 복합 상황에서는 실제 적용 대상을 완벽히 복원하지 못한다.

기간 선택은 이벤트와 주문에 동일한 UTC 반열림 구간 `[시작일 00:00, 종료일 다음날 00:00)`을 적용한다. 시각이 손상된 이벤트에는 이벤트 날짜를 대체 기준으로 사용한다. 공개 CSV의 event_date는 속성 시간대이며 시뮬레이션의 UTC 날짜와 합산하지 않는다. 삭제 전 거래 ID가 manifest의 앞선 이력에도 없다면 정답이 불완전해 PARTIALLY_EVALUABLE로 표시하고 Precision·Recall·FP·TN은 반환하지 않는다.

## 모니터링 흐름

`monitoring.load_event_csv` 또는 공개 집계/dataLayer 로더 → `monitoring.inspect_data`의 기존 규칙 검사와 `volume_anomalies` → `ui.monitor` 대시보드. 이벤트별 이전 최대 7개 관측일 중앙값에 대해 최소 3일·중앙값 5건 이상일 때 0.5배 미만 또는 2배 초과를 신호로 삼는다. 누락 날짜를 0으로 채우지 않으며 사전에 정의하지 않은 이벤트명도 대상으로 삼는다. 통계 신호는 원인 확정이 아니고 미탐이 가능하다. `monitor` 상태는 Research Lab의 주입 데이터와 독립이다. 독립 원장이 없거나 금액·통화가 불완전하면 매출 차이를 계산하지 않는다. 원장과 이벤트의 사용자·세션 연결을 확인할 수 있을 때에만 기존 기기·채널 탐지기를 적용한다.

## 의사결정 지원 인터페이스

`decision_support.capabilities(events, orders, missing, kind, source)`는 단위·기간·제공 필드·결측과 데이터 한계를 반환한다. `dependency_map(findings)`은 KPI와 관련 발견을, `decision_gates(capability, findings)`는 업무별 상태와 필요 근거를 DataFrame으로 반환한다. `prioritize(findings)`와 `incident_report(...)`는 제한적인 규칙 기반 우선순위 및 구조화 보고서를 반환한다. 향후 Growth Flow는 이 함수를 정기 실행하는 외부 오케스트레이터에서, Growth Copilot은 반환 결과를 입력으로 사용할 수 있다. 두 시스템 및 자동 알림은 구현하지 않았다.

`public_data_adapter.adapt_bigquery_json`은 BigQuery 중첩 JSON 배열/JSONL을 새 DataFrame으로 변환하며 event_params를 행으로 펼치지 않는다. 내부 ID는 파일 행별 로컬 식별자다. event_timestamp는 GA 수신 UTC이며 원래 속성 시간대 event_date는 `event_params._export_event_date_property_timezone`에 보존한다. 내부 날짜는 수신 UTC 날짜다. 통화·금액과 내부 이벤트 요구사항이 다른 공개 데이터의 관련 규칙은 평가 불가로 둔다. 이 변환은 실제 데이터 검증 전이다.
