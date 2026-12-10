# 기존 도구와의 관계

Growth Signal은 아래 서비스를 대체하지 않는 로컬 프로토타입이다. 각 도구는 설정, 제품 및 요금제에 따라 추가 기능을 제공할 수 있다. 아래는 문서에서 확인한 기능과 이 프로젝트의 결합 목적에 대한 비교이지, 해당 도구가 다른 기능을 제공하지 않는다는 주장이 아니다.

| 도구 | 문서에서 확인한 역할 | 이 프로젝트에서 연결하려는 질문 |
|---|---|---|
| [GA4](https://developers.google.com/analytics/devguides/collection/ga4/ecommerce) | 이커머스 행동 이벤트 수집과 측정 | 원장·검사 결과를 근거로 어떤 업무를 보류할 것인가 |
| [Google Tag Manager](https://support.google.com/tagmanager/answer/6102821) | 태그 배포 및 관리 | 태그 변경 이력과 수집 차이를 어떻게 조사할 것인가 |
| [BigQuery](https://cloud.google.com/bigquery/docs/data-quality-scan) | SQL 분석 및 데이터 품질 스캔 | 규칙 결과를 마케팅 KPI 및 업무별 해석과 어떻게 연결할 것인가 |
| [Looker Studio](https://support.google.com/looker-studio/answer/06292570) | 연결된 데이터의 보고·시각화 | 확인 불가와 원인 가설을 의사결정에 어떻게 전달할 것인가 |
| [Datadog Data Observability](https://docs.datadoghq.com/data_observability/) | 데이터 상태 관찰 및 조사 기능 | 제한된 로컬 데이터에서 원장 비교 및 대응 보고서 실험 |

비교를 위한 실제 제품 벤치마크, 라이선스·비용·전 기능 조사는 수행하지 않았다. Growth Signal은 실시간 모니터링이나 상용 제품 수준의 보안·연동을 제공하지 않는다.
