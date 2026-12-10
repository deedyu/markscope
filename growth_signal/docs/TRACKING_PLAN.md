# 이벤트 Tracking Plan

아래 필수는 **프로젝트 정책**이다. 공통 필드와 타입은 데이터 사전 및 JSON 스키마를 따른다. `user_pseudo_id`, `source`, `medium`은 null 허용 및 검토 대상이다. 이벤트 발생 순서는 강제하지 않는다. 고객이 모든 단계를 거치거나 모든 이벤트가 관측된다고 가정하지 않는다.

공식 GA4의 권장 이벤트는 이벤트별로 요구사항이 다르다. 공식 참조상 purchase의 `transaction_id`와 `items`는 필수이며, `value`가 설정되면 `currency`가 필요하다. item은 `item_id` 또는 `item_name` 중 하나가 필요하다. 이 프로젝트는 상품 대조를 위해 둘 다 요구하고 purchase 값도 필수로 둔다. 아래 예시는 내부 형식이며 GA4 전송 페이로드가 아니다. 공식 요구사항은 [이벤트 참조](https://developers.google.com/analytics/devguides/collection/ga4/reference/events)를 확인한다. `session_start` 및 `page_view`의 자동 수집은 설정과 플랫폼에 좌우된다.

공통 정상 예: `event_id=E001`, `event_timestamp=2026-11-01T12:00:00Z`, `event_date=2026-11-01`, `session_id=S001`, `items=[]`, `event_params={}`. 공통 오류 예: `event_timestamp=잘못된시간` (UTC 형식 위반). ID와 이름은 문자열, 금액과 수량은 정수, items는 배열, event_params는 객체다. 모든 이벤트의 필수 공통 필드 및 타입을 검증한다.

## session_start

- 발생 조건 / 목적: 세션 시작 / 세션 측정
- 파라미터 및 필수 여부: session_id; 공통 필드 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `session_id=S001`. 오류 예: `event_id 누락`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 세션 수. 실제 GA4: GA4 자동 수집.

## page_view

- 발생 조건 / 목적: 페이지 표시 / 페이지 이용
- 파라미터 및 필수 여부: page_location; 공통 필드 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `event_params={page_location: https://example.test/}`. 오류 예: `event_id 누락`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 페이지 조회수. 실제 GA4: 웹 태그 설정에 따라 자동 수집.

## view_item_list

- 발생 조건 / 목적: 상품 목록 표시 / 목록 노출
- 파라미터 및 필수 여부: items; items: 상품 1개 이상 필수; value 제공 시 currency 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `items=[{item_id: P001, item_name: ORVEN 티셔츠, item_category: 의류, price: 29000, quantity: 1}]`. 오류 예: `items=[]`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 상품 목록 조회수. 실제 GA4: 별도 구현.

## select_item

- 발생 조건 / 목적: 목록에서 상품 선택 / 목록 반응
- 파라미터 및 필수 여부: items; items: 상품 1개 이상 필수; value 제공 시 currency 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `items=[{item_id: P001, item_name: ORVEN 티셔츠, item_category: 의류, price: 29000, quantity: 1}]`. 오류 예: `items=[]`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 목록 클릭률. 실제 GA4: 별도 구현.

## view_item

- 발생 조건 / 목적: 상품 상세 표시 / 상품 관심
- 파라미터 및 필수 여부: items; items: 상품 1개 이상 필수; value 제공 시 currency 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `items=[{item_id: P001, item_name: ORVEN 티셔츠, item_category: 의류, price: 29000, quantity: 1}]`. 오류 예: `items=[]`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 상품 조회수. 실제 GA4: 별도 구현.

## add_to_cart

- 발생 조건 / 목적: 장바구니 추가 / 구매 의도
- 파라미터 및 필수 여부: items; items: 상품 1개 이상 필수; value 제공 시 currency 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `items=[{item_id: P001, item_name: ORVEN 티셔츠, item_category: 의류, price: 29000, quantity: 1}]`. 오류 예: `items=[]`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 장바구니 추가 수. 실제 GA4: 별도 구현.

## view_cart

- 발생 조건 / 목적: 장바구니 표시 / 장바구니 이용
- 파라미터 및 필수 여부: items; items: 상품 1개 이상 필수; value 제공 시 currency 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `items=[{item_id: P001, item_name: ORVEN 티셔츠, item_category: 의류, price: 29000, quantity: 1}]`. 오류 예: `items=[]`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 장바구니 조회수. 실제 GA4: 별도 구현.

## remove_from_cart

- 발생 조건 / 목적: 장바구니에서 제거 / 이탈 이해
- 파라미터 및 필수 여부: items; items: 상품 1개 이상 필수; value 제공 시 currency 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `items=[{item_id: P001, item_name: ORVEN 티셔츠, item_category: 의류, price: 29000, quantity: 1}]`. 오류 예: `items=[]`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 장바구니 제거 수. 실제 GA4: 별도 구현.

## begin_checkout

- 발생 조건 / 목적: 결제 시작 / 결제 의도
- 파라미터 및 필수 여부: items; items: 상품 1개 이상 필수; value 제공 시 currency 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `items=[{item_id: P001, item_name: ORVEN 티셔츠, item_category: 의류, price: 29000, quantity: 1}]`. 오류 예: `items=[]`.
- 검증: 공통 타입·필수 필드와 위 조건 확인.
- KPI: 결제 시작 수. 실제 GA4: 별도 구현.

## purchase

- 발생 조건 / 목적: 주문 완료 / 매출 측정
- 파라미터 및 필수 여부: transaction_id, currency, value, items; items: 상품 1개 이상 필수; transaction_id, currency, value 필수; value 제공 시 currency 필수. 그 외 공통 필드는 데이터 사전 참조.
- 타입: 문자열 ID·통화, 정수 금액·수량, items 배열 및 event_params 객체.
- 정상 예: `items=[{item_id: P001, item_name: ORVEN 티셔츠, item_category: 의류, price: 29000, quantity: 1}], transaction_id=T001, currency=KRW, value=29000`. 오류 예: `transaction_id=null`.
- 검증: 공통 타입·필수 필드와 위 조건 확인; 구매 금액은 항목 합 및 원장과 대조.
- KPI: 구매 수 및 측정 매출. 실제 GA4: 별도 구현.
