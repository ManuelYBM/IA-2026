"""Smoke test: Streamlit puede ejecutar la página aun cuando la API esté apagada."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_renders_empty_and_api_down_state():
    path = Path(__file__).resolve().parents[1] / "ui/streamlit_app.py"
    app = AppTest.from_file(str(path)).run(timeout=20)
    assert not app.exception
    assert [tab.label for tab in app.tabs] == ["💬 Consultar", "📥 Ingestar", "📚 Corpus"]
    assert any("No se pudo conectar" in item.value for item in app.error)
