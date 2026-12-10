# 데이터 품질 규칙

이 문서는 설계이며 검증 엔진이나 탐지 결과가 아니다. 규칙 정의의 기계 판독 원본은 `config/validation_rules.yaml`이다. `error`는 기준 위반, `review`는 추가 증거가 필요한 상태다. 원장 대조는 기간, 데이터 완결성과 지연을 확인한 후에만 판정한다. 아래 기준은 모두 프로젝트 정책이다. GA4 공식 구현 검토에는 [검증 가이드](https://developers.google.com/analytics/devguides/collection/ga4/validate-ecommerce)를 별도로 사용한다.

## GS_EVENT_NAME — 정의되지 않은 이벤트명

- 설명: 정의되지 않은 이벤트명 여부를 확인한다. 적용: all; 심각도: error; 필드: event_name.
- 방법 / 기대: 허용 목록 비교 / 목록에 포함.
- 메시지: 정의되지 않은 이벤트명 확인 필요. 영향: 퍼널 집계 누락.
- 필요한 증거: 이벤트 로그. 기준: project_policy.

## GS_REQUIRED — 필수 파라미터 누락

- 설명: 필수 파라미터 누락 여부를 확인한다. 적용: all; 심각도: error; 필드: event_name.
- 방법 / 기대: 이벤트별 필수 필드 확인 / 필수 값 존재.
- 메시지: 필수 파라미터 누락 확인 필요. 영향: 분석 차원 누락.
- 필요한 증거: 이벤트 로그. 기준: project_policy.

## GS_TYPE — 데이터 타입 오류

- 설명: 데이터 타입 오류 여부를 확인한다. 적용: all; 심각도: error; 필드: event_name.
- 방법 / 기대: 스키마 타입 비교 / 정의된 타입.
- 메시지: 데이터 타입 오류 확인 필요. 영향: 집계 실패.
- 필요한 증거: 이벤트 로그. 기준: project_policy.

## GS_TX_MISSING — 구매 거래 ID 누락

- 설명: 구매 거래 ID 누락 여부를 확인한다. 적용: purchase; 심각도: error; 필드: transaction_id.
- 방법 / 기대: 빈 값 확인 / 거래 ID 존재.
- 메시지: 구매 거래 ID 누락 확인 필요. 영향: 주문 대조 불가.
- 필요한 증거: 이벤트 로그. 기준: project_policy.

## GS_TX_DUPLICATE — 구매 거래 ID 중복

- 설명: 구매 거래 ID 중복 여부를 확인한다. 적용: purchase; 심각도: error; 필드: transaction_id.
- 방법 / 기대: 원시 로그 거래 ID 그룹 개수 / 거래 ID당 1건.
- 메시지: 구매 거래 ID 중복 확인 필요. 영향: 측정 매출 과대.
- 필요한 증거: 원시 이벤트 로그. 기준: project_policy.

## GS_ORDER_EVENT_MISSING — 주문 대비 구매 이벤트 누락

- 설명: 주문 대비 구매 이벤트 누락 여부를 확인한다. 적용: purchase; 심각도: error; 필드: transaction_id.
- 방법 / 기대: 대조 기간과 지연 허용 후 원장 기준 anti-join / 각 주문에 구매 1건.
- 메시지: 주문 대비 구매 이벤트 누락 확인 필요. 영향: 측정 매출 과소.
- 필요한 증거: 완전한 주문 원장 및 수집 완료 이벤트. 기준: project_policy.

## GS_UNKNOWN_ORDER — 원장에 없는 구매 거래

- 설명: 원장에 없는 구매 거래 여부를 확인한다. 적용: purchase; 심각도: review; 필드: transaction_id.
- 방법 / 기대: 대조 기간과 지연 허용 후 이벤트 기준 anti-join / 원장에 존재.
- 메시지: 원장에 없는 구매 거래 확인 필요. 영향: 측정 매출 과대 가능.
- 필요한 증거: 완전한 주문 원장 및 수집 완료 이벤트. 기준: project_policy.

## GS_PRODUCT_MISMATCH — 상품 기준정보 불일치

- 설명: 상품 기준정보 불일치 여부를 확인한다. 적용: commerce; 심각도: review; 필드: items.
- 방법 / 기대: 상품 ID와 이름/카테고리 비교 / 기준정보와 일치.
- 메시지: 상품 기준정보 불일치 확인 필요. 영향: 상품별 집계 오류 가능.
- 필요한 증거: 시점이 맞는 상품 기준정보. 기준: project_policy.

## GS_QUANTITY — 상품 수량 오류

- 설명: 상품 수량 오류 여부를 확인한다. 적용: commerce; 심각도: error; 필드: items.
- 방법 / 기대: 각 quantity 정수 및 양수 확인 / quantity > 0.
- 메시지: 상품 수량 오류 확인 필요. 영향: 수량 및 매출 왜곡.
- 필요한 증거: 이벤트 로그. 기준: project_policy.

## GS_VALUE — 구매 금액 불일치

- 설명: 구매 금액 불일치 여부를 확인한다. 적용: purchase; 심각도: error; 필드: value, items.
- 방법 / 기대: 항목별 price × quantity 합산 및 원장 대조 / value = 항목 합 = order_value.
- 메시지: 구매 금액 불일치 확인 필요. 영향: 매출 왜곡.
- 필요한 증거: 이벤트, 주문 및 주문 상세. 기준: project_policy.

## GS_CURRENCY — 통화 정보 오류

- 설명: 통화 정보 오류 여부를 확인한다. 적용: commerce; 심각도: error; 필드: currency.
- 방법 / 기대: value가 있으면 KRW 확인 / value 존재 시 currency=KRW.
- 메시지: 통화 정보 오류 확인 필요. 영향: 매출 비교 오류.
- 필요한 증거: 이벤트 로그. 기준: project_policy.

## GS_IDENTITY — 사용자 식별자 누락

- 설명: 사용자 식별자 누락 여부를 확인한다. 적용: all; 심각도: review; 필드: user_pseudo_id.
- 방법 / 기대: 빈 값 확인; 동의·수집 설정 조사 / 식별자 존재 또는 사유 확인.
- 메시지: 사용자 식별자 누락 확인 필요. 영향: 사용자 연결 제한.
- 필요한 증거: 이벤트 및 동의/수집 설정. 기준: project_policy.

## GS_TIME — 이벤트 시간 형식 오류

- 설명: 이벤트 시간 형식 오류 여부를 확인한다. 적용: all; 심각도: error; 필드: event_timestamp, event_date.
- 방법 / 기대: UTC 형식과 날짜 일치 확인 / 유효 UTC 시각 및 UTC 날짜 일치.
- 메시지: 이벤트 시간 형식 오류 확인 필요. 영향: 기간 집계 오류.
- 필요한 증거: 이벤트 로그. 기준: project_policy.

## GS_ACQUISITION — 유입 정보 누락

- 설명: 유입 정보 누락 여부를 확인한다. 적용: all; 심각도: review; 필드: source, medium.
- 방법 / 기대: 빈 값 확인 및 직접 유입·동의 확인 / 값 존재 또는 사유 확인.
- 메시지: 유입 정보 누락 확인 필요. 영향: 채널 귀속 제한.
- 필요한 증거: 이벤트 및 유입/동의 설정. 기준: project_policy.

## GS_TIME_ORDER — 이벤트 시간 순서 검토

- 설명: 이벤트 시간 순서 검토 여부를 확인한다. 적용: all; 심각도: review; 필드: session_id, event_timestamp.
- 방법 / 기대: 동일 세션의 명백한 시간 이상 검토 / 지연·동시 발생 가능성 검토.
- 메시지: 이벤트 시간 순서 검토 확인 필요. 영향: 퍼널 해석 제한.
- 필요한 증거: 이벤트 및 수집 시각 정보. 기준: project_policy.

## 실행 결과의 현재 상태

`summarize_rules`는 PASS, FAIL, WARNING, NOT_APPLICABLE을 반환한다. `GS_TIME_ORDER`는 수집 시각 등 추가 증거가 없어 NOT_APPLICABLE이며 경로 순서를 강제하지 않는다. 원장이나 상품 기준이 없으면 관련 참조 규칙은 NOT_APPLICABLE이다. 원장 누락·구매 중복·금액 불일치의 FAIL은 프로젝트 정책상 CRITICAL로 표시한다. `order_items`가 제공되면 구매 당시 단가·수량과 이벤트 항목도 대조한다. 이 분류는 GA4 공식 심각도가 아니다.
