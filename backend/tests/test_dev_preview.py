"""Tests for the temporary Phase 2 preview endpoint."""

from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient

from app.main import app


def test_dev_preview_returns_sections_and_skill_comparison() -> None:
    stream = BytesIO()
    document = Document()
    document.add_paragraph("SUMMARY")
    document.add_paragraph("Software engineer with a history of building applications.")
    document.add_paragraph("SKILLS")
    document.add_paragraph("Python and React")
    document.add_paragraph("EXPERIENCE")
    document.add_paragraph("Built and maintained software services for product teams.")
    document.save(stream)

    response = TestClient(app).post(
        "/api/dev/preview",
        files={"resume_file": ("resume.docx", stream.getvalue())},
        data={"job_description": "Python and SQL experience required for this role."},
    )

    assert response.status_code == 200
    payload = response.json()
    assert "summary" in payload["sections"]
    assert payload["sections_found"] == ["summary", "skills", "experience"]
    assert payload["sections_missing"] == ["education", "projects"]
    assert payload["jd_skills"] == ["python", "sql"]
    assert payload["resume_skills"] == ["python", "react"]
    assert payload["matched"] == ["python"]
    assert payload["missing"] == ["sql"]
