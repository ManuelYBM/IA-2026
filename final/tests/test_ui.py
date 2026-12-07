"""Smoke test: Streamlit puede ejecutar la página aun cuando la API esté apagada."""

from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest


def test_streamlit_renders_empty_and_api_down_state():
    path = Path(__file__).resolve().parents[1] / "ui/streamlit_app.py"
    app = AppTest.from_file(str(path)).run(timeout=20)
    assert not app.exception
    assert [tab.label for tab in app.tabs] == ["💬 Consultar", "📥 Ingestar", "📚 Corpus"]
    assert any("No se pudo conectar" in item.value for item in app.error)


def test_streamlit_chat_displays_reply_without_pending_rerun(monkeypatch):
    class Response:
        is_error = False
        status_code = 200

        def __init__(self, payload):
            self.payload = payload

        def json(self):
            return self.payload

    def fake_request(method, url, **_):
        if url.endswith("/health"):
            return Response({
                "index": {"state": "ready"},
                "corpus": {"state": "ready"},
                "google_key_configured": True,
            })
        if url.endswith("/corpus"):
            return Response({"documents": []})
        assert method == "POST" and url.endswith("/query")
        return Response({
            "answer": "Respuesta visible.",
            "citations": [],
            "generation_provider": "google_ai",
            "generation_model": "gemini-3.5-flash-lite",
            "generation_mode": "grounded",
            "abstained": False,
        })

    monkeypatch.setattr(httpx, "request", fake_request)
    path = Path(__file__).resolve().parents[1] / "ui/streamlit_app.py"
    app = AppTest.from_file(str(path)).run(timeout=20)
    app.chat_input[0].set_value("Hola").run(timeout=20)

    state = app.session_state.filtered_state
    assert [message["role"] for message in state["messages"]] == ["user", "assistant"]
    assert state["messages"][-1]["content"] == "Respuesta visible."
    assert "pending_question" not in state
    assert len(app.chat_message) == 2
    assert not app.exception
