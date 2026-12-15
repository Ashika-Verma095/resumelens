"""Tests for the temporary development parsing endpoint."""

from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient
import pytest
from reportlab.pdfgen import canvas

from app.main import app

client = TestClient(app)
LONG_TEXT = "Ada Lovelace builds reliable software systems with Python and clear documentation."


def make_docx() -> bytes:
    """Create a valid resume DOCX in memory."""
    stream = BytesIO()
    document = Document()
    document.add_paragraph(LONG_TEXT)
    document.save(stream)
    return stream.getvalue()


def make_pdf() -> bytes:
    """Create a valid text PDF in memory."""
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.drawString(72, 720, LONG_TEXT)
    pdf.save()
    return stream.getvalue()


def test_parse_endpoint_accepts_docx() -> None:
    response = client.post("/api/parse", files={"resume_file": ("resume.docx", make_docx())})
    assert response.status_code == 200
    assert response.json()["filename"] == "resume.docx"
    assert LONG_TEXT in response.json()["text"]


def test_parse_endpoint_accepts_pdf() -> None:
    response = client.post("/api/parse", files={"resume_file": ("resume.pdf", make_pdf())})
    assert response.status_code == 200
    assert LONG_TEXT in response.json()["text"]


def test_parse_endpoint_rejects_bad_type_with_error_shape() -> None:
    response = client.post("/api/parse", files={"resume_file": ("resume.txt", b"text")})
    assert response.status_code == 400
    assert set(response.json()) == {"error"}


def test_parse_endpoint_rejects_oversized_file_with_error_shape() -> None:
    response = client.post(
        "/api/parse",
        files={"resume_file": ("resume.pdf", b"x" * (5 * 1024 * 1024 + 1))},
    )
    assert response.status_code == 413
    assert set(response.json()) == {"error"}


def test_validation_errors_use_error_shape() -> None:
    response = client.post("/api/parse")
    assert response.status_code == 422
    assert set(response.json()) == {"error"}


def test_unexpected_errors_are_generic_and_use_error_shape(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.main as main_module

    def fail(*args: object, **kwargs: object) -> None:
        raise RuntimeError("private error details")

    monkeypatch.setattr(main_module, "extract_text", fail)
    non_raising_client = TestClient(app, raise_server_exceptions=False)
    response = non_raising_client.post(
        "/api/parse", files={"resume_file": ("resume.docx", make_docx())}
    )
    assert response.status_code == 500
    assert response.json() == {"error": "Internal server error."}
    assert "private error details" not in response.text


def test_http_errors_use_error_shape() -> None:
    response = client.get("/no-such-route")
    assert response.status_code == 404
    assert set(response.json()) == {"error"}
