"""FastAPI application entry point and stateless resume analysis endpoint."""

from dataclasses import asdict
import logging

from fastapi import Depends, FastAPI, File, Form, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartParser
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings
from app.schemas import AnalyzeResponse
from app.services.dates import date_section_warnings, estimate_experience_months, extract_date_ranges
from app.services.embeddings import Embedder, SentenceTransformerEmbedder
from app.services.keywords import (
    compare_skills, extract_skills_from_section,
)
from app.services.parser import (
    CorruptFileError, EmptyTextError, FileTooLargeError,
    UnsupportedFileTypeError, extract_text_with_source,
)
from app.services.profile import extract_profile
from app.services.scoring import (
    calculate_overall_score, keyword_match_score, semantic_similarity_score,
    structure_quality_score,
)
from app.services.sections import detect_sections, extract_languages, get_section_status
from app.services.suggestions import LLMClient, configured_gemini_client, get_suggestions

logger = logging.getLogger(__name__)
app = FastAPI(title="ResumeLens API")
MultiPartParser.spool_max_size = float("inf")


class InMemoryUploadMiddleware:
    """Bound and buffer analyze uploads so multipart parsing cannot spool to disk."""

    def __init__(self, application: ASGIApp, max_body_bytes: int) -> None:
        self.application = application
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Replay a bounded request from memory or return HTTP 413."""
        if scope["type"] != "http" or scope.get("path") != "/api/analyze":
            await self.application(scope, receive, send)
            return
        messages: list[Message] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                messages.append(message)
                break
            size += len(message.get("body", b""))
            if size > self.max_body_bytes:
                await JSONResponse(
                    status_code=413, content={"error": "Request exceeds the maximum upload size."}
                )(scope, receive, send)
                return
            messages.append(message)
            if not message.get("more_body", False):
                break
        index = 0

        async def replay() -> Message:
            nonlocal index
            if index < len(messages):
                message = messages[index]
                index += 1
                return message
            return await receive()

        await self.application(scope, replay, send)


app.add_middleware(InMemoryUploadMiddleware, max_body_bytes=settings.max_file_size_bytes + 64 * 1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_embedder() -> Embedder:
    """Provide the lazy real embedder; tests override this dependency."""
    return SentenceTransformerEmbedder()


def get_llm_client() -> LLMClient | None:
    """Provide an optional Gemini client without requiring a configured API key."""
    return configured_gemini_client()


@app.exception_handler(UnsupportedFileTypeError)
@app.exception_handler(EmptyTextError)
@app.exception_handler(CorruptFileError)
async def bad_upload_handler(request: Request, error: Exception) -> JSONResponse:
    """Return invalid or unreadable uploads using the common error shape."""
    return JSONResponse(status_code=400, content={"error": str(error)})


@app.exception_handler(FileTooLargeError)
async def oversized_upload_handler(request: Request, error: FileTooLargeError) -> JSONResponse:
    """Return oversized files as HTTP 413."""
    return JSONResponse(status_code=413, content={"error": str(error)})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    """Normalize FastAPI validation errors."""
    return JSONResponse(status_code=422, content={"error": "Invalid request."})


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, error: HTTPException) -> JSONResponse:
    """Normalize explicit HTTP errors."""
    detail = error.detail if isinstance(error.detail, str) else "Request failed."
    return JSONResponse(status_code=error.status_code, content={"error": detail})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
    """Log details server-side and keep internal errors out of API responses."""
    logger.exception("Unhandled request error", exc_info=error)
    return JSONResponse(status_code=500, content={"error": "Internal server error."})


@app.get("/api/health")
def health() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze_resume(
    resume_file: UploadFile = File(...),
    job_description: str = Form(...),
    embedder: Embedder = Depends(get_embedder),
    llm_client: LLMClient | None = Depends(get_llm_client),
) -> AnalyzeResponse:
    """Analyze an in-memory resume; FastAPI runs this sync route in its worker pool."""
    if not 100 <= len(job_description) <= 10_000:
        raise HTTPException(status_code=400, detail="Job description must be 100 to 10,000 characters.")
    content = resume_file.file.read(settings.max_file_size_bytes + 1)
    resume_text, extraction_source = extract_text_with_source(content, resume_file.filename or "")
    sections = detect_sections(resume_text)
    sections_found, sections_missing = get_section_status(sections)
    profile = extract_profile(resume_text, email_from_ocr=extraction_source == "ocr")
    date_ranges = extract_date_ranges(resume_text)

    comparison = compare_skills(resume_text, job_description)
    resume_skills = list(comparison["resume_skills"])
    for item in extract_skills_from_section(sections.get("skills", "")):
        value = item["canonical"]
        if value is None:
            continue
        if value.casefold() not in {skill.casefold() for skill in resume_skills}:
            resume_skills.append(value)
    jd_skills = list(comparison["jd_skills"])
    other_terms = list(comparison["extra_jd_candidates"])
    keyword = keyword_match_score(jd_skills, resume_skills)
    semantic = semantic_similarity_score(resume_text, job_description, embedder)
    structure, structure_breakdown = structure_quality_score(sections_found, profile, date_ranges, resume_text)
    overall, component_scores = calculate_overall_score(keyword, semantic, structure)

    resume_match_set = {skill.casefold() for skill in resume_skills}
    matched = [skill for skill in jd_skills if skill.casefold() in resume_match_set]
    missing = [skill for skill in jd_skills if skill.casefold() not in resume_match_set]
    analysis_data = {
        "matched_keywords": matched,
        "missing_keywords": missing,
        "other_terms": other_terms,
        "sections_found": sections_found,
        "sections_missing": sections_missing,
        "warnings": date_section_warnings(resume_text, date_ranges),
        "candidate_profile": asdict(profile),
        "experience_months_estimate": estimate_experience_months(date_ranges),
        "structure_breakdown": structure_breakdown,
        "score_breakdown": dict(component_scores),
        "overall_score": overall,
        "resume_sections": sections,
    }
    # This synchronous endpoint is run by FastAPI in its worker pool, including HTTP I/O.
    suggestions = get_suggestions(analysis_data, llm_client, enabled=settings.enable_llm)
    return AnalyzeResponse(
        overall_score=overall,
        score_breakdown=component_scores,
        matched_keywords=matched,
        missing_keywords=missing,
        other_terms=other_terms,
        sections_found=sections_found,
        sections_missing=sections_missing,
        warnings=analysis_data["warnings"],
        suggestions=suggestions,
        candidate_profile=asdict(profile),
        experience_months_estimate=estimate_experience_months(date_ranges),
        languages_found=extract_languages(sections.get("languages", "")),
        structure_breakdown=structure_breakdown,
    )
