# GA4 / GTM 로컬 데모

`tracking_demo/index.html`은 가상 상품, 로컬 dataLayer 로그 및 테스트 구매를 보여준다. 실제 결제와 개인 정보 수집은 없다. GTM ID를 직접 입력하면 컨테이너를 로드할 수 있으나 실제 계정 연결은 검증하지 않았다. 자동 수집 이벤트는 이 데모에서 별도로 발송하지 않는다.

실제 연동은 사용자가 별도 계정에서 GA4 속성 및 웹 데이터 스트림을 만들고, GTM 컨테이너를 생성해 테스트 페이지에 설치한다. Google 태그를 설정하고 dataLayer 변수 및 Custom Event Trigger를 만들어 각 GA4 이벤트 태그에 연결한다. Tag Assistant 미리보기와 GA4 DebugView에서 파라미터, 구매 ID 및 중복 여부를 확인한다. 이미 자동 수집되는 이벤트를 중복 발송하지 않는다. 실사용 전 동의 및 개인정보 정책을 검토한다. 공식 [이커머스 가이드](https://developers.google.com/analytics/devguides/collection/ga4/ecommerce)와 [검증 가이드](https://developers.google.com/analytics/devguides/collection/ga4/validate-ecommerce)를 참고한다.

로컬 실행: 프로젝트 루트에서 `python growth_signal/tracking_demo/serve.py` 후 `http://127.0.0.1:18502`를 연다. 상품 선택, 장바구니 추가, 장바구니 확인, 결제, 테스트 구매 후 화면의 dataLayer를 확인한다. 브라우저에서 이 흐름과 중복 클릭 방지를 확인했으나 로그 다운로드와 가져오기는 검증했으며 삭제와 외부 GTM 전송은 검증하지 않았다. 테스트 계정의 GTM ID를 입력하고 명시적으로 연결 버튼을 누르기 전에는 Google 스크립트를 로드하지 않는다. 연결 후 Google 태그, 이벤트별 Custom Event Trigger와 ecommerce 변수 매핑을 사용자가 설정하고 Tag Assistant 및 DebugView로 확인한다. 다운로드 로그는 Event Inspector의 추적 로그로 가져올 수 있다. 변환은 로컬 이벤트 ID를 부여하고 원본에 없는 사용자·세션·기기는 비워 두며, 원장 대조는 판단 불가다.
