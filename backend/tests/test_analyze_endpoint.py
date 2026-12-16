"""API contract tests using synthetic in-memory resumes and fake embeddings."""

from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from app.main import app, get_embedder
from app.schemas import AnalyzeResponse
from app.config import settings


class FakeEmbedder:
    """Provide deterministic vectors based on shared technical terms."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        resume, jd = texts
        shared = bool({"python", "fastapi", "sql"} & set(resume.casefold().split()) & set(jd.casefold().split()))
        return [[1.0, 0.0], [1.0, 0.0] if shared else [0.0, 1.0]]


def _client() -> TestClient:
    """Return a client whose embedding dependency never loads a model."""
    app.dependency_overrides[get_embedder] = lambda: FakeEmbedder()
    return TestClient(app)


def _docx() -> bytes:
    """Build a synthetic resume in memory."""
    output = BytesIO()
    document = Document()
    for paragraph in [
        "Morgan Example", "Software Engineer", "morgan@example.test", "+1 555 555 0100",
        "SUMMARY", "Software engineer focused on reliable Python services and data applications.",
        "SKILLS", "Python, FastAPI, SQL", "EXPERIENCE", "2020 - Present",
        "- Built Python services with FastAPI and SQL for data workflows.",
        "EDUCATION", "Bachelor of Science in Computing", "PROJECTS", "Python reporting application.",
    ]:
        document.add_paragraph(paragraph)
    document.save(output)
    return output.getvalue()


def _pdf() -> bytes:
    """Build a searchable synthetic PDF resume in memory."""
    output = BytesIO()
    page = canvas.Canvas(output)
    for index, line in enumerate([
        "SUMMARY", "Python engineer delivering useful data services and applications.",
        "SKILLS", "Python, SQL", "EXPERIENCE", "Built services that helped teams automate reporting.",
    ]):
        page.drawString(50, 780 - index * 24, line)
    page.save()
    return output.getvalue()


def _jd(extra: str = "") -> str:
    """Create a valid-length synthetic JD."""
    return "Seeking a Python engineer with FastAPI and SQL experience. " + ("Build dependable services and collaborate across teams. " * 2) + extra


def test_analyze_docx_response_matches_schema_and_exposes_additive_fields() -> None:
    response = _client().post(
        "/api/analyze", files={"resume_file": ("resume.docx", _docx())},
        data={"job_description": _jd()},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    validated = AnalyzeResponse.model_validate(payload)
    assert validated.candidate_profile.name == "Morgan Example"
    assert validated.sections_found == ["summary", "skills", "experience", "education", "projects"]
    assert validated.score_breakdown.keyword_match is not None
    assert "python" in [skill.casefold() for skill in validated.matched_keywords]
    assert validated.suggestions == []
    assert set(payload) == {
        "overall_score", "score_breakdown", "matched_keywords", "missing_keywords",
        "other_terms", "sections_found", "sections_missing", "warnings", "suggestions",
        "candidate_profile", "experience_months_estimate", "languages_found", "structure_breakdown",
    }
    assert set(payload["matched_keywords"] + payload["missing_keywords"]) <= {
        "python", "fastapi", "sql", "rest api", "docker", "aws", "javascript",
        "django", "postgresql", "git", "github", "pytest", "communication",
    }
    assert "word_count" in payload["structure_breakdown"]
    assert payload["structure_breakdown"]["word_count"] > 0


def test_analyze_accepts_pdf() -> None:
    response = _client().post(
        "/api/analyze", files={"resume_file": ("resume.pdf", _pdf(), "application/pdf")},
        data={"job_description": _jd()},
    )
    assert response.status_code == 200, response.text


def test_matching_resume_scores_higher_than_unrelated_resume() -> None:
    client = _client()
    good = client.post("/api/analyze", files={"resume_file": ("resume.docx", _docx())}, data={"job_description": _jd()})
    unrelated_jd = "Seeking an experienced marketing professional for campaign planning and brand strategy. " + "Communicate clearly with stakeholders and manage creative programs. " * 2
    unrelated = client.post("/api/analyze", files={"resume_file": ("resume.docx", _docx())}, data={"job_description": unrelated_jd})
    assert good.status_code == unrelated.status_code == 200
    assert good.json()["overall_score"] > unrelated.json()["overall_score"]


def test_short_jd_returns_400_error_shape() -> None:
    response = _client().post("/api/analyze", files={"resume_file": ("resume.docx", _docx())}, data={"job_description": "Too short"})
    assert response.status_code == 400
    assert set(response.json()) == {"error"}


def test_bad_file_returns_400_error_shape() -> None:
    response = _client().post("/api/analyze", files={"resume_file": ("resume.txt", b"not supported")}, data={"job_description": _jd()})
    assert response.status_code == 400
    assert set(response.json()) == {"error"}


def test_oversized_file_returns_413_error_shape() -> None:
    response = _client().post(
        "/api/analyze", files={"resume_file": ("resume.pdf", b"x" * (settings.max_file_size_bytes + 1))},
        data={"job_description": _jd()},
    )
    assert response.status_code == 413
    assert set(response.json()) == {"error"}


def test_missing_required_field_returns_422_error_shape() -> None:
    response = _client().post("/api/analyze", files={"resume_file": ("resume.docx", _docx())})
    assert response.status_code == 422
    assert set(response.json()) == {"error"}


def test_too_long_jd_returns_400_error_shape() -> None:
    response = _client().post(
        "/api/analyze", files={"resume_file": ("resume.docx", _docx())},
        data={"job_description": "x" * 10001},
    )
    assert response.status_code == 400
    assert set(response.json()) == {"error"}


def test_unmatched_noun_chunks_are_separate_and_do_not_affect_keyword_score() -> None:
    jd = (
        "The ideal applicant should understand paper folding, maintain purple ceramic tiles, "
        "sort unusual letters, and organize quiet rooms. " * 2
    )
    response = _client().post(
        "/api/analyze", files={"resume_file": ("resume.docx", _docx())},
        data={"job_description": jd},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["score_breakdown"]["keyword_match"] is None
    assert payload["matched_keywords"] == []
    assert payload["missing_keywords"] == []
    assert payload["other_terms"]


def test_endpoint_warning_is_generic_when_job_date_is_outside_experience_section() -> None:
    output = BytesIO()
    document = Document()
    for line in [
        "Synthetic Candidate", "candidate@example.test", "SKILLS", "Python",
        "Backend Engineer | Example Organization", "April 2023 - Present",
        "Built reliable services with Python and SQL.",
    ]:
        document.add_paragraph(line)
    document.save(output)
    jd = "Python engineer role requiring reliable systems and clear collaboration. " * 2
    response = _client().post(
        "/api/analyze", files={"resume_file": ("synthetic.docx", output.getvalue())},
        data={"job_description": jd},
    )

    assert response.status_code == 200, response.text
    warning = response.json()["warnings"]
    assert warning == [
        "1 date range found outside experience; section attribution may be unreliable."
    ]
    assert "Synthetic Candidate" not in warning[0]
    assert "candidate@example.test" not in warning[0]
    assert "Example Organization" not in warning[0]


def test_routes_removed_after_analyze_pipeline_replaced_them() -> None:
    paths = {route.path for route in app.routes}
    assert "/api/parse" not in paths
    assert "/api/dev/preview" not in paths
