# BigQuery 공개 데이터 가이드

[공식 공개 샘플](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)은 2020-11-01~2021-01-31 난독화 데이터다. 일부 값은 대체되었고 내부 일관성이 제한된다. 실제 주문 원장이 없어 구매 누락을 확정할 수 없다. 이 프로젝트에서는 쿼리를 실행하거나 인증하지 않았다.

사용자가 직접 BigQuery Sandbox의 제한과 현재 비용을 확인한 뒤 SQL 편집기에 `sql/` 쿼리를 복사하고, 실행 전 처리 바이트를 확인한다. 결제 계정 활성화는 필요하지 않은 범위에서만 진행한다. 각 SQL의 SELECT가 예상 반환 열을 명시한다. 결과 CSV는 Data Explorer에서 별도로 업로드할 수 있다.

`event_params`와 `items`는 반복 RECORD라 `UNNEST`로 항목을 펼친다. 두 배열을 동시에 펼치면 행이 곱해질 수 있으므로 상관 서브쿼리 등을 사용한다. `traffic_source`는 최초 획득 정보로 세션 출처가 아니다. SQL은 날짜 접미사 범위를 제한한다. 세션 출처 근사, 퍼널, 시계열 이상과 Looker 집계용 쿼리는 작성했지만 실행·dry run은 수행하지 않았다.

## SQL별 목적과 예상 열 (모두 실행·dry run 미검증)

- `public_exploration.sql`: 이벤트 종류와 발생 수·사용자 수(`event_name`, `events`, `users`).
- `public_daily.sql`: 일자·기기·이벤트별 수와 사용자(`event_date`, `device_category`, `event_name`, `events`, `users`).
- `public_missing_params.sql`: purchase 거래 ID 및 통화 결측 건수. 원장 대비 누락률이 아니다.
- `public_purchase_quality.sql`: 거래 ID별 구매 건수, 금액·상품 결측 및 금액 차이. 난독화로 불일치가 실제 오류라는 뜻은 아니다.
- `public_acquisition.sql`: 최초 사용자 획득 출처·매체별 사용자와 구매 이벤트 수.
- `public_sessions.sql`: 관측된 세션 파라미터 출처·매체와 세션 키 수. 세션 내 출처 변화 및 귀속 로직으로 한 세션이 여러 그룹에 나타날 수 있다. GA 보고서의 세션 귀속과 다르다.
- `public_device_conversion.sql`: 기기별 사용자·구매 사용자·비율. 같은 사용자는 복수 기기에 속할 수 있다.
- `public_funnel.sql`: 사용자별 조회→장바구니→결제→구매 순서에 따른 누적 사용자 수. 수신 시각 동률이나 지연은 제외·왜곡될 수 있다.
- `public_anomaly.sql`: 일별 구매 건수와 이전 관측일 평균. 관측되지 않은 날짜는 0으로 채우지 않는다.
- `public_looker.sql`: 일자·기기·이벤트별 건수와 사용자 수. 서로 다른 행의 고유 사용자 수를 합산하면 중복된다.

실행 전 BigQuery 편집기에서 유효성 및 예상 처리 바이트를 확인하고 현재 무료 한도 및 비용을 직접 확인한다. 샘플은 난독화되어 있으며 원장 대조가 불가능하다.

## 중첩 이벤트 JSON 입력

`sql/public_event_export.sql`은 `event_params`, `ecommerce`, `items`를 이벤트 행과 함께 보존하는 제한된 추출 초안이다. 쿼리 전 예상 조회량·비용을 BigQuery에서 직접 확인하고 사용자가 수동 실행한다. 본 저장소에서는 SQL과 dry run을 실행하지 않았다. 결과를 JSONL로 내려받아 데이터 가져오기에서 **BigQuery 중첩 JSON**을 선택한다. 변환기의 지원 형식과 한계는 ARCHITECTURE.md를 참조한다. 공개 자료에는 독립 원장이 없으며 전체 매출 오차·실제 구매 누락은 계산하지 않는다.
