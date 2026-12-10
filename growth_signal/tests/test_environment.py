"""초기 Python 및 Streamlit 실행 환경 확인."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_runs() -> None:
    """앱이 예외 없이 실행되고 제목을 표시하는지 확인한다."""
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=15).run()
    assert not app.exception
    assert app.title[0].value == "MARKSCOPE"
