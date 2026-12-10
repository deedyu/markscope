# MARKSCOPE

FROM CUSTOMER DATA TO MARKETING ACTION  
고객 행동을 읽고, 마케팅의 다음 방향을 설계하다.

## 1. 프로젝트 소개

MARKSCOPE는 고객 행동 데이터에서 성과 변화를 찾고, 이를 마케팅 가설과 실행 계획으로 연결하는 분석 도구입니다. 관측 사실과 제안을 구분하고, 데이터가 부족하면 판단을 보류합니다.

## 2. 기획 배경 및 목표

이벤트 수가 변해도 고객 행동의 변화인지 측정의 차이인지 바로 알기 어렵습니다. 유입과 구매의 변화를 비교하고, 기기·요일별 차이를 탐색해 검증 가능한 마케팅 전략과 실험 계획을 수립하는 것을 목표로 합니다.

## 3. 분석 데이터 및 개발 환경

| 항목 | 내용 |
|---|---|
| 프로젝트 | 데이터 기반 마케팅 분석 포트폴리오 · 개발 기록: 2026.12.05–12.10 |
| 분석 자료 | 사용자가 GA4 공개 샘플 집계로 제공한 CSV. [Google 공식 데이터셋 안내](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) |
| 분석 기간 | 2020.11.01–2021.01.31 |
| 데이터 규모 | 4,143개 집계 행 · 이벤트 4,295,584건 |
| 개발 환경 | Python 3.13 · Pandas · NumPy · Streamlit · Plotly · macOS |

Google의 공개 샘플은 난독화된 과거 자료입니다. 프로젝트의 [일별 집계 SQL](growth_signal/sql/public_daily.sql)은 동일한 날짜·기기·이벤트 집계 형식을 사용하지만, 제공된 CSV의 실제 추출 쿼리와 BigQuery 출처는 확인하지 못했습니다. CSV는 저장소에 포함되지 않으며, 독립 주문 원장과 광고비가 없어 실제 매출 오차나 광고 효율을 확정할 수 없습니다.

## 4. 주요 기능 및 화면 구성

아래는 실제 서비스 화면이며, 일부는 데이터 가져오기 전 상태입니다. 이미지를 클릭하면 원본을 볼 수 있습니다.

<table>
<tr>
<td width="50%" valign="top"><strong>성과 개요</strong><br><br><a href="screenshots/01_overview.png"><img src="screenshots/01_overview.png" width="100%" alt="성과 개요 화면"></a><br>전체 이벤트와 주요 지표의 변화를 살펴보고 우선 확인할 기간을 찾습니다.</td>
<td width="50%" valign="top"><strong>고객 행동 분석</strong><br><br><a href="screenshots/02_customer_analysis.png"><img src="screenshots/02_customer_analysis.png" width="100%" alt="고객 행동 분석 화면"></a><br>이벤트 추이와 기기·요일별 차이를 비교해 고객 행동의 변화 후보를 탐색합니다.</td>
</tr>
<tr>
<td width="50%" valign="top"><strong>성과 진단</strong><br><br><a href="screenshots/03_performance_diagnosis.png"><img src="screenshots/03_performance_diagnosis.png" width="100%" alt="성과 진단 화면"></a><br>유입·구매, 프로모션, 요일과 기기의 관측 근거를 검토하고 추가 조사가 필요한 문제를 찾습니다.</td>
<td width="50%" valign="top"><strong>마케팅 전략</strong><br><br><a href="screenshots/04_marketing_strategy.png"><img src="screenshots/04_marketing_strategy.png" width="100%" alt="마케팅 전략 화면"></a><br>분석 사실을 바탕으로 원인 가설, 실행안과 검증할 실험 계획을 세웁니다.</td>
</tr>
<tr>
<td width="50%" valign="top"><strong>분석 보고서</strong><br><br><a href="screenshots/05_report.png"><img src="screenshots/05_report.png" width="100%" alt="분석 보고서 화면"></a><br>선택한 사례와 근거, 전략 제안을 보고서로 정리해 공유합니다.</td>
<td width="50%" valign="top"><strong>데이터 관리</strong><br><br><a href="screenshots/06_data_management.png"><img src="screenshots/06_data_management.png" width="100%" alt="데이터 관리 화면"></a><br>분석할 파일이나 시연 데이터를 선택하고 데이터의 출처와 분석 가능 범위를 확인합니다.</td>
</tr>
<tr>
<td width="50%" valign="top"><strong>고급 분석 및 실험</strong><br><br><a href="screenshots/07_advanced_analysis.png"><img src="screenshots/07_advanced_analysis.png" width="100%" alt="고급 분석 및 실험 화면"></a><br>데이터 품질과 오류 주입, 가상 A/B 실험을 별도로 검토합니다.</td>
<td width="50%" valign="top"><strong>사용 가이드</strong><br><br><a href="screenshots/08_user_guide.png"><img src="screenshots/08_user_guide.png" width="100%" alt="사용 가이드 화면"></a><br>입력 형식과 화면별 사용 순서, 결과를 해석할 때의 주의사항을 확인합니다.</td>
</tr>
</table>

## 5. 실제 데이터 분석 사례

두 사례는 제공받은 CSV를 직접 재계산한 결과입니다. 해당 CSV가 Google 공개 데이터에서 추출되었는지는 확인되지 않았습니다. 세션 시작과 구매는 이벤트 건수이며 고유 사용자나 구매 전환율이 아닙니다.

### 사례 1. 유입 활동보다 구매 이벤트가 더 크게 줄었을까?

![동일한 46일 기간의 세션 시작과 구매 이벤트 변화](screenshots/case_period_comparison.svg)

- **핵심 발견:** 이전 46일 대비 최근 46일에 세션 시작은 187,197→167,773건(-10.4%), 구매 이벤트는 3,804→1,888건(-50.4%)으로 감소했습니다.
- **마케팅 인사이트:** 구매 이벤트의 감소 폭이 더 컸습니다. 실제 구매 감소인지 수집 차이인지는 확인되지 않았습니다.
- **실행 제안:** 유입 구성과 상품 상세·결제 과정을 점검하고, 구매 안내 개선 가설을 고유 세션 기준으로 검증합니다.

### 사례 2. 평일과 주말의 방문 활동은 다를까?

![평일과 주말의 일평균 세션 시작 이벤트](screenshots/case_weekday_comparison.svg)

- **핵심 발견:** 일평균 세션 시작은 평일 4,232.8건, 주말 2,956.9건으로 주말이 약 30.1% 적었습니다.
- **마케팅 인사이트:** 요일별 활동 차이는 관측됐지만 요일이 원인이라는 뜻은 아닙니다.
- **실행 제안:** 공휴일·프로모션 일정과 유입 구성을 확인한 뒤 요일별 콘텐츠 노출과 상품 조회 반응을 비교합니다.

두 그래프는 서비스 화면 캡처가 아닌 CSV 집계값을 시각화한 것입니다.

## 6. 마케팅 전략 제안

구매 과정의 안내와 요일별 콘텐츠 편성을 우선 검토합니다. 실제 고객을 식별하거나 캠페인 효과를 측정한 것은 아니며, 고유 세션·유입 채널·주문 원장과 캠페인 일정이 확보된 후 대조군과 실험군을 비교해야 합니다.

## 7. 기대 효과

- 성과 변화의 우선 조사 대상을 선정하고 고객 행동 가설을 구체화합니다.
- 관측 근거를 실행 및 성과 검증 계획으로 연결합니다.
- 수집 범위와 데이터 한계를 함께 확인해 근거가 부족한 판단을 줄입니다.

## 8. 개선 과정 및 프로젝트 회고

자체 검토를 통해 복잡한 메뉴를 마케팅 질문 중심으로 정리했습니다. 이벤트 규모 차이는 정규화와 실제 발생량을 함께 표시하고, 불완전한 주·월 비교는 관측 일수와 완전한 기준 기간을 구분하도록 개선했습니다. 집계 데이터만으로 고객 경로나 인과관계를 알 수 없다는 한계도 확인했습니다.

## 9. 설치 및 실행 방법

```bash
cd MARKSCOPE
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r growth_signal/requirements.txt
python -m streamlit run growth_signal/app.py
```

[분석 사례와 한계](growth_signal/docs/PUBLIC_DATA_CASE_STUDY.md) · [데이터 모델](growth_signal/docs/DATA_MODEL.md) · [검증 규칙](growth_signal/docs/VALIDATION_RULES.md) · [테스트 보고서](growth_signal/docs/TEST_REPORT.md) · [BigQuery 가이드](growth_signal/docs/BIGQUERY_GUIDE.md) · [SQL](growth_signal/sql/)
