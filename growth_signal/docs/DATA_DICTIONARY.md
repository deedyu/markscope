# 데이터 사전

모든 ID는 문자열, 금액은 KRW의 정수 원 단위다. 실수 연산을 피하며, 이 범위에서는 소수 통화를 지원하지 않는다. 이벤트 및 주문 시각은 ISO 8601 UTC `YYYY-MM-DDTHH:MM:SSZ`, 날짜는 UTC `YYYY-MM-DD`다. 필수 여부의 최종 기계 판독 형식은 `config/event_schema.json`을 참조한다. nullable은 관측되지 않을 수 있으며 자동으로 오류라고 확정하지 않는다.

| 테이블 | 필드 | 의미 / 타입 |
|---|---|---|
| products | product_id, product_name, category | 상품 식별자, 이름, 분류 / 문자열 |
| products | price, currency | 현재 기준가 / 정수, KRW / 문자열 |
| users | user_id | 가상 고객 기본키 / 문자열 |
| users | acquisition_source, acquisition_medium | 최초 획득 출처와 매체 / 문자열 |
| users | device_category, first_visit_date | 최초 예시 기기 / 문자열, 최초 방문 날짜 / 날짜 문자열 |
| orders | transaction_id, user_id, session_id | 주문 기본키, 고객 참조, 구매 세션 / 문자열 |
| orders | order_timestamp, currency, order_value | UTC 주문 시각, KRW, 주문 총액 / 문자열, 문자열, 정수 |
| order_items | transaction_id, product_id | 주문·상품 참조 / 문자열 |
| order_items | unit_price, quantity, item_value | 주문 시 단가, 양의 정수 수량, 단가×수량 / 정수 |
| events | event_id, event_name | 프로젝트 이벤트 고유 ID, 이벤트명 / 문자열 |
| events | event_timestamp, event_date | UTC 시각 및 해당 UTC 날짜 / 문자열 |
| events | user_pseudo_id | 가상 익명 ID / 문자열 또는 null |
| events | session_id, device_category | 세션 식별자와 기기 / 문자열 |
| events | source, medium | 이벤트 유입 출처·매체 / 문자열 또는 null; 사용자 최초 획득값과 다를 수 있음 |
| events | transaction_id, currency, value | 거래 ID, 통화, 상품 합계 / 문자열·문자열·정수 또는 null; purchase는 필수 |
| events | items | 상품 배열; 각 원소는 item_id, item_name, item_category, price(정수), quantity(양의 정수) |
| events | event_params | 추가 파라미터 객체; page_view의 page_location 등 |

`event_id`, `session_id`는 프로젝트 내부 식별자다. 제품·주문·사용자 ID는 샘플의 범위에서 고유하다.
