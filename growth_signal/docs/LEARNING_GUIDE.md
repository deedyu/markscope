# 학습 가이드

1. `data_generator.py`의 시드와 주문 생성 부분을 읽는다. 시드는 같은 입력에서 같은 난수를 재현하기 위해 사용한다.
2. `fault_injector.py`는 복사본에만 오류를 넣고 manifest에 정답을 기록한다. 원본과 정답은 검증 입력에 포함하지 않는다.
3. `validator.py`는 이벤트와 원장을 거래 ID로 비교한다. 원장이 없으면 대조 불가를 반환한다.
4. `impact_analyzer.py`는 원장과 이벤트의 매출을 비교한다. 이 차이는 실제 손실이 아니다.
5. `evaluation.py`는 주입 정답과 발견 결과를 비교한다. Precision은 발견 중 정답 비율, Recall은 정답 중 발견 비율이다.
6. `app.py`는 각 함수를 화면에 연결한다. 기업에서는 수집 장애 조사나 마케팅 지표 점검에 유사한 원리를 쓸 수 있지만 이 프로젝트는 실제 운영 경험이 아니다.

## Pandas와 결측값

정수 금액과 결측값을 한 열에 넣으면 Pandas가 열을 실수형으로 바꾸거나 `None`을 `NaN`으로 표현할 수 있다. 그러면 100원이 100.0이 되어 정수 스키마 검사에서 거짓 오류가 발생한다. 생성·주입 시 이벤트 `value` 열을 object로 만들어 정수와 결측을 보존하며, 평가에서는 `None`과 `NaN`을 동일한 결측으로 비교한다. `test_generation_reproducible_and_consistent`와 `test_evaluation_missing_values_are_not_false_positives`가 이 회귀를 확인한다.

`health_score.py`는 결과를 프로젝트 정의 점수와 Critical 수로 요약하고, `anomaly_detector.py`는 이전 날짜 중앙값과 원장·이벤트 차이를 비교한다. 결과는 원인을 확정하지 않는다. `evaluate`만 주입 manifest를 사용하며 `validator`는 접근하지 않는다. 입출력과 한계는 ARCHITECTURE.md에 설명되어 있다.

## 기간과 외부 데이터 읽기

`data_loader.py`의 `filter_period`는 시뮬레이션 이벤트와 주문의 UTC 시작일 00:00 이상, 종료일 다음 날 00:00 미만을 동일하게 선택한다. 이벤트 시각이 잘못되면 기록된 이벤트 날짜를 사용하고, 둘 다 없으면 제외한 수를 화면에 표시한다. `load_public_csv`는 선택한 SQL 결과의 열을 검사하고 원시 이벤트와 집계 결과를 구분한다. 서로 겹칠 수 있는 집계 사용자 수는 합산하지 않는다.

`datalayer_to_events`는 demo의 ecommerce 객체를 내부 이벤트 형식으로 변환한다. 변환용 이벤트 ID는 로컬에서 부여하며, 원본에 없는 사용자·세션은 만들지 않는다. `Event Inspector`에서 이 로그를 검증하면 원장 대조는 NOT_APPLICABLE이고 내부 필수 필드 누락이 나타날 수 있다. 이는 GA4가 수집에 실패했다는 뜻이 아니다.

## 의사결정 무결성 흐름

1. `monitoring.py`는 이벤트를 읽어 원장을 선택적으로 대조한다. 원본 정답 manifest는 전달하지 않는다.
2. `public_data_adapter.py`는 중첩 GA4 JSON을 한 이벤트당 한 행으로 변환한다. GA 수신 시각과 속성 시간대 날짜는 다르다.
3. `decision_support.py`는 실제 제공된 필드와 기준자료를 확인한다. 다음으로 KPI 의존관계와 업무별 정책을 YAML에서 읽어 부족한 자료를 NOT_EVALUABLE로 표시한다.
4. 우선순위와 보고서는 관측된 규칙 위반 및 그 근거에서 만든다. 가설이나 손실액을 사실로 만들지 않는다.
5. 실험실의 시뮬레이션과 성능 평가는 실제 업로드 자료와 분리된다. 자동 정기 검사는 구현하지 않았다.

통계적 유의성과 실제 실험 유효성은 다르다. A/B 가상 실험의 정규 근사 구간·검정은 충분한 성공과 실패, 독립 사용자를 가정한다. 조기 종료·반복 확인, 실험군 편향, 수집 누락은 보정하지 않는다.
