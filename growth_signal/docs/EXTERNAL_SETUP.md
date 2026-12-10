# 외부 연동 및 배포 수동 작업

이 저장소는 외부 계정에 로그인하거나 데이터를 전송하지 않았다. 아래는 사용자가 별도로 선택할 작업이다.

- BigQuery: 샌드박스 및 현재 한도를 확인하고 공개 데이터 SQL을 검증 또는 dry run한 후 처리 바이트를 확인한다. BIGQUERY_GUIDE.md 참조.
- GA4/GTM: 테스트 속성, 웹 스트림, GTM 컨테이너·태그·트리거·변수를 직접 설정하고 Tag Assistant 및 DebugView에서 확인한다. GA4_GTM_GUIDE.md 참조.
- Looker Studio: 검증된 집계 데이터와 계정을 직접 연결한다. LOOKER_STUDIO_GUIDE.md 참조.
- GitHub 및 Streamlit Community Cloud: 자격 증명과 개인정보가 없는지 검토하고 원격 업로드·배포를 별도로 승인한다. DEPLOYMENT_GUIDE.md 참조.

서비스의 요금제와 정책은 변경될 수 있으므로 사용자가 실행 시점에 확인해야 한다.

## 프로젝트 파일에서 시작하기

1. `growth_signal/sql/`의 쿼리와 `BIGQUERY_GUIDE.md`를 읽고 BigQuery 콘솔에서 예상 처리량과 비용을 확인한 뒤 직접 실행한다. 결과 CSV를 Data Explorer의 공개 데이터 모드에 올리고 해당 SQL 결과 유형을 선택한다. 일별·이벤트별·Looker·구매 품질·필수 필드·유입·기기·퍼널·시계열 형식과 원시 이벤트 형식의 필수 열은 화면에 표시된다.
2. `python growth_signal/tracking_demo/serve.py`로 로컬 데모를 연 뒤 이벤트 로그를 내려받는다. Streamlit Event Inspector의 추적 로그를 선택해 JSON을 가져오고 검증한다. 실제 수집은 GTM 컨테이너 ID 입력과 태그·트리거 매핑, Tag Assistant 및 GA4 DebugView 확인이 추가로 필요하다.
3. Looker Studio는 `sql/public_looker.sql`의 실제 실행 결과를 사용자가 직접 연결한다. 집계된 고유 사용자 수는 서로 다른 그룹에 걸쳐 합산하지 않는다.
