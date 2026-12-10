"""기존 UI 흐름 테스트를 현재 세로형 내비게이션에 연결한다."""
from growth_signal.ui.navigation import LAB


def choose(app, label):
    """사용자가 실제 라디오와 연구실 선택 상자를 조작한다."""
    if label in LAB:
        app.sidebar.radio[0].set_value('🧪 고급 분석 및 실험').run()
        app.sidebar.selectbox[0].set_value(label).run()
    elif label in ('데이터 품질 진단','이상 징후 및 원인','KPI 영향 분석','의사결정 안전장치','장애 대응 보고서'):
        app.sidebar.radio[0].set_value('🧪 고급 분석 및 실험').run()
        page='기술적 장애 대응 보고서' if label=='장애 대응 보고서' else '데이터 품질 및 이상 진단'
        app.sidebar.selectbox[0].set_value(page).run()
    else:
        mapping={'통합 대시보드':'📊 성과 개요','데이터 가져오기':'🗂 데이터 관리','데이터 관리':'🗂 데이터 관리',
                 '연결 및 분석 범위':'🗂 데이터 관리','데이터 품질 진단':'🩺 데이터 진단','이상 징후 및 원인':'🩺 데이터 진단',
                 'KPI 영향 분석':'🩺 데이터 진단','의사결정 안전장치':'🩺 데이터 진단','장애 대응 보고서':'📋 인사이트 및 보고서'}
        app.sidebar.radio[0].set_value(mapping[label]).run()
    return app
