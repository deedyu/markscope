# 데이터 모델과 대조

모든 데이터는 ORVEN 가상 브랜드의 수작업 예시이며 실제 수집 데이터가 아니다. 데이터 간 대조(Data Reconciliation)는 신뢰할 주문 원장과 수집 이벤트를 거래 ID로 비교하는 작업이다.

```mermaid
erDiagram
 USERS ||--o{ ORDERS : places
 ORDERS ||--|{ ORDER_ITEMS : contains
 PRODUCTS ||--o{ ORDER_ITEMS : identifies
 USERS ||--o{ EVENTS : maps_to_pseudonym
 ORDERS ||--o| EVENTS : reconciles_purchase
```

`users.user_id`와 `events.user_pseudo_id`는 별개다. 이 샘플에 한해 `anon-` + user_id로 결정적으로 연결한다. 이는 가상 테스트용 규칙이며 실제 GA4의 ID 생성 방식이 아니다. 실제 연동은 동의 및 개인정보 정책을 고려한 별도 안전한 매핑이 필요하며 항상 연결된다고 가정하지 않는다. `session_id`는 이 프로젝트의 문자열이며 GA4 `ga_session_id`와 동일하다고 가정하지 않는다.

구매 대조는 같은 기간·완결 상태의 `orders.transaction_id`와 원시 purchase를 비교한다. 누락/초과 판정 전 수집 지연, 시간 범위, 원장 완전성을 확인한다. 구매 값은 주문 당시 항목별 `unit_price × quantity` 합계이며 세금·배송비·쿠폰·환불은 범위 밖이다. 현재 상품 가격과 주문 당시 가격은 달라질 수 있어 주문 가격을 따로 보존한다. 이벤트 중복은 원시 로그 기준이며 GA4 보고서의 중복 제거 결과와 다르다.

## 세 종류의 스키마

- GA4 수집: 태그가 보내는 이벤트 이름과 파라미터 및 items 배열. 권장 이벤트마다 조건이 다르다.
- BigQuery Export: GA4가 내보내는 중첩·반복 RECORD. `event_params`, `items` 등이 반복 구조이며 `event_timestamp`는 GA 수신 시각을 나타내는 UTC 마이크로초, `event_date`는 속성 시간대 날짜다.
- 프로젝트 내부: JSONL의 평탄한 공통 필드, 객체 `event_params`, 배열 `items`; 발생 시각을 ISO 8601 UTC 초 단위 문자열과 UTC 날짜로 사용. 수신 시각과 발생 시각은 다를 수 있다. 변환 시 시간대, 단위, 반복 필드 및 식별자 매핑이 필요하다. `event_id`는 프로젝트 고유 ID로 GA4 표준 수집 필드가 아니다.

참고: [GA4 이커머스](https://developers.google.com/analytics/devguides/collection/ga4/ecommerce), [이벤트 참조](https://developers.google.com/analytics/devguides/collection/ga4/reference/events), [BigQuery Export](https://support.google.com/analytics/answer/7029846).
