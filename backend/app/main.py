"""FastAPI application with bounded, stateless resume analysis."""

import asyncio
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict
import logging
import math
import uuid

from fastapi import Depends, FastAPI, File, Form, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.requests import Request
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartParser
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings
from app.limiting import ConcurrencyGate, RateLimiter, resolve_client_ip
from app.schemas import (
    AnalyzeResponse,
    CareerChatRequest,
    CareerChatResponse,
    CareerRoadmap,
    CareerRoadmapPdfRequest,
    CareerRoadmapRequest,
    OrganizationReportRequest,
    OrganizationScreenResponse,
    BuilderDraft,
    BuilderGenerateRequest,
    BuilderGenerateResponse,
    BuilderPdfRequest,
)
from app.services.agent_prompt import CHAT_JSON_SCHEMA, CHAT_PROMPT, ROADMAP_JSON_SCHEMA, ROADMAP_PROMPT
from app.services.career_agent import (
    JSONLLMClient,
    answer_chat_fallback,
    build_roadmap_fallback,
    serialize_prompt_data,
    validate_llm_chat_answer,
    validate_llm_roadmap,
)
from app.services.dates import date_section_warnings, estimate_experience_months, extract_date_ranges
from app.services.embeddings import Embedder, SentenceTransformerEmbedder
from app.services.keywords import compare_skills, extract_skills, extract_skills_from_section
from app.services.parser import (
    CorruptFileError,
    EmptyTextError,
    FileTooLargeError,
    UnsupportedFileTypeError,
    extract_text_with_source,
)
from app.services.roadmap_pdf import render_roadmap_pdf
from app.services.organization import screen_resume_bytes
from app.services.organization_pdf import render_organization_report
from app.services.builder import BUILDER_PROMPT, build_resume_fallback, extract_builder_draft, validate_generated_resume
from app.services.builder_pdf import render_resume_pdf
from app.services.agent_prompt import BUILDER_JSON_SCHEMA
from app.services.profile import extract_profile
from app.services.scoring import (
    calculate_overall_score,
    keyword_match_score,
    semantic_similarity_score,
    structure_quality_score,
)
from app.services.sections import detect_sections, extract_languages, get_section_status
from app.services.suggestions import LLMClient, configured_gemini_client, get_suggestions

logger = logging.getLogger(__name__)
MAX_MULTIPART_OVERHEAD_BYTES = 128 * 1024
MAX_REQUEST_BODY_BYTES = settings.max_file_size_bytes + MAX_MULTIPART_OVERHEAD_BYTES
RETRY_AFTER_BUSY_SECONDS = 2

# Keep multipart uploads in memory; the request middleware independently caps total bytes.
MultiPartParser.spool_max_size = float("inf")
_rate_limiter = RateLimiter(settings.rate_limit_per_minute, settings.rate_limit_per_day)
_org_rate_limiter = RateLimiter(settings.org_rate_limit_per_minute, settings.org_rate_limit_per_day)
_analysis_gate = ConcurrencyGate(settings.max_concurrent_analyses)
_analysis_executor = ThreadPoolExecutor(
    max_workers=settings.max_concurrent_analyses,
    thread_name_prefix="resumelens-analysis",
)


class InMemoryUploadMiddleware:
    """Bound request bodies for resume uploads and roadmap PDF inputs."""

    def __init__(self, application: ASGIApp, max_body_bytes: int) -> None:
        self.application = application
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Replay a bounded request from memory or return HTTP 413."""
        if scope["type"] != "http" or scope.get("path") not in {
            "/api/analyze", "/api/career/roadmap/pdf", "/api/org/screen", "/api/org/report/pdf",
            "/api/builder/extract", "/api/builder/generate", "/api/builder/pdf",
        } or scope.get("method") != "POST":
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
                    status_code=413,
                    content={"error": "Request exceeds the maximum upload size."},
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


class RequestSecurityMiddleware:
    """Assign request IDs, apply security headers, and reject excess requests early."""

    def __init__(self, application: ASGIApp) -> None:
        self.application = application

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Add a request ID and apply route-specific early limits."""
        if scope["type"] != "http":
            await self.application(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        scope["resumelens.request_id"] = request_id
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        is_limited_post = scope.get("path") in {
            "/api/analyze", "/api/career/roadmap", "/api/career/chat",
            "/api/career/roadmap/pdf", "/api/org/screen", "/api/org/report/pdf",
            "/api/builder/extract", "/api/builder/generate", "/api/builder/pdf",
        } and scope.get("method") == "POST"

        if is_limited_post:
            raw_length = headers.get(b"content-length")
            if raw_length is not None:
                try:
                    content_length = int(raw_length)
                except ValueError:
                    await self._respond(
                        scope, receive, send, request_id, 400,
                        {"error": "Invalid Content-Length header."},
                    )
                    return
                if content_length < 0 or content_length > MAX_REQUEST_BODY_BYTES:
                    await self._respond(
                        scope, receive, send, request_id, 413,
                        {"error": "Request exceeds the maximum upload size."},
                    )
                    return

            client = scope.get("client")
            peer_ip = client[0] if client else None
            forwarded_for = headers.get(b"x-forwarded-for", b"").decode("latin-1")
            client_ip = resolve_client_ip(peer_ip, forwarded_for, settings.trusted_proxy_count)
            limiter = _org_rate_limiter if scope.get("path", "").startswith("/api/org/") else _rate_limiter
            allowed, retry_after = limiter.check(client_ip)
            if not allowed:
                rate_message = (
                    "Organization rate limit exceeded. Try again later."
                    if scope.get("path", "").startswith("/api/org/")
                    else "Analysis rate limit exceeded. Try again later."
                )
                await self._respond(
                    scope, receive, send, request_id, 429,
                    {"error": rate_message},
                    extra_headers=[(b"retry-after", str(retry_after).encode("ascii"))],
                )
                return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                response_headers = list(message.get("headers", []))
                response_headers.extend([
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"x-request-id", request_id.encode("ascii")),
                ])
                if scope.get("path") in {
                    "/api/analyze", "/api/career/roadmap", "/api/career/chat", "/api/career/roadmap/pdf",
                    "/api/org/screen", "/api/org/report/pdf",
                    "/api/builder/extract", "/api/builder/generate", "/api/builder/pdf",
                }:
                    response_headers.append((b"cache-control", b"no-store"))
                message = {**message, "headers": response_headers}
            await send(message)

        await self.application(scope, receive, send_with_headers)

    @staticmethod
    async def _respond(
        scope: Scope,
        receive: Receive,
        send: Send,
        request_id: str,
        status_code: int,
        content: dict[str, str],
        extra_headers: list[tuple[bytes, bytes]] | None = None,
    ) -> None:
        """Return a protected early response with the normal JSON error shape."""
        response_headers = [
            (b"cache-control", b"no-store"),
            (b"x-content-type-options", b"nosniff"),
            (b"referrer-policy", b"no-referrer"),
            (b"x-request-id", request_id.encode("ascii")),
        ]
        response_headers.extend(extra_headers or [])
        request_headers = {key.lower(): value for key, value in scope.get("headers", [])}
        origin = request_headers.get(b"origin")
        if origin in {allowed.encode("latin-1") for allowed in settings.allowed_origins}:
            response_headers.extend([
                (b"access-control-allow-origin", origin),
                (b"vary", b"Origin"),
            ])
        header_map = {key.decode("ascii"): value.decode("ascii") for key, value in response_headers}
        await JSONResponse(status_code=status_code, content=content, headers=header_map)(
            scope, receive, send
        )


app = FastAPI(
    title="ResumeLens API",
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)
app.add_middleware(InMemoryUploadMiddleware, max_body_bytes=MAX_REQUEST_BODY_BYTES)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)
app.add_middleware(RequestSecurityMiddleware)


def get_embedder() -> Embedder:
    """Provide the lazy real embedder; tests override this dependency."""
    return SentenceTransformerEmbedder()


def get_llm_client() -> LLMClient | None:
    """Provide an optional Gemini client without requiring a configured API key."""
    return configured_gemini_client()


def _request_id(request: Request) -> str:
    """Return the ID assigned by the outer request middleware."""
    return str(request.scope.get("resumelens.request_id", "unknown"))


def _log_request_error(request: Request, error: Exception, level: int = logging.WARNING) -> None:
    """Log only request ID and exception type, never an untrusted error message."""
    logger.log(
        level,
        "Request handled request_id=%s error_type=%s",
        _request_id(request),
        type(error).__name__,
    )


@app.exception_handler(UnsupportedFileTypeError)
@app.exception_handler(EmptyTextError)
@app.exception_handler(CorruptFileError)
async def bad_upload_handler(request: Request, error: Exception) -> JSONResponse:
    """Return invalid or unreadable uploads using the common error shape."""
    _log_request_error(request, error)
    return JSONResponse(status_code=400, content={"error": str(error)})


@app.exception_handler(FileTooLargeError)
async def oversized_upload_handler(request: Request, error: FileTooLargeError) -> JSONResponse:
    """Return oversized files as HTTP 413."""
    _log_request_error(request, error)
    return JSONResponse(status_code=413, content={"error": str(error)})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    """Normalize FastAPI validation errors without logging submitted values."""
    _log_request_error(request, error)
    return JSONResponse(status_code=422, content={"error": "Invalid request."})


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, error: HTTPException) -> JSONResponse:
    """Normalize explicit HTTP errors and keep details out of logs."""
    _log_request_error(request, error)
    detail = error.detail if isinstance(error.detail, str) else "Request failed."
    return JSONResponse(
        status_code=error.status_code,
        content={"error": detail},
        headers=error.headers,
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
    """Log only sanitized metadata and keep internal errors out of API responses."""
    _log_request_error(request, error, logging.ERROR)
    return JSONResponse(status_code=500, content={"error": "Internal server error."})


@app.get("/api/health")
def health() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_resume(
    request: Request,
    resume_file: UploadFile = File(...),
    job_description: str = Form(...),
    embedder: Embedder = Depends(get_embedder),
    llm_client: LLMClient | None = Depends(get_llm_client),
) -> AnalyzeResponse:
    """Analyze in a bounded worker; a timeout response never frees a busy slot early."""
    if not 100 <= len(job_description) <= 10_000:
        raise HTTPException(status_code=400, detail="Job description must be 100 to 10,000 characters.")
    if not _analysis_gate.try_acquire():
        raise HTTPException(
            status_code=503,
            detail="Analysis capacity is busy. Try again shortly.",
            headers={"Retry-After": str(RETRY_AFTER_BUSY_SECONDS)},
        )

    try:
        content = await resume_file.read(settings.max_file_size_bytes + 1)
        if len(content) > settings.max_file_size_bytes:
            raise FileTooLargeError(
                f"File exceeds the maximum size of {settings.max_file_size_mb} MB."
            )
        worker = _analysis_executor.submit(
            _analyze_bytes,
            content,
            resume_file.filename or "",
            job_description,
            embedder,
            llm_client,
            _request_id(request),
        )
    except Exception:
        _analysis_gate.release()
        raise

    # The concurrent future callback runs when CPU work actually ends, including after timeout.
    worker.add_done_callback(_release_analysis_slot)
    try:
        return await asyncio.wait_for(
            asyncio.wrap_future(worker),
            timeout=settings.analyze_timeout_seconds,
        )
    except asyncio.TimeoutError as error:
        raise HTTPException(status_code=504, detail="Analysis timed out. Please retry.") from error


@app.post("/api/org/screen", response_model=OrganizationScreenResponse)
async def organization_screen(
    request: Request,
    resume_file: UploadFile = File(...),
    job_description: str = Form(...),
    embedder: Embedder = Depends(get_embedder),
) -> OrganizationScreenResponse:
    """Screen one in-memory resume using the existing local scoring components."""
    if not 100 <= len(job_description) <= 10_000:
        raise HTTPException(status_code=400, detail="Job description must be 100 to 10,000 characters.")
    if not _analysis_gate.try_acquire():
        raise HTTPException(
            status_code=503, detail="Analysis capacity is busy. Try again shortly.",
            headers={"Retry-After": str(RETRY_AFTER_BUSY_SECONDS)},
        )
    try:
        content = await resume_file.read(settings.max_file_size_bytes + 1)
        if len(content) > settings.max_file_size_bytes:
            raise FileTooLargeError(f"File exceeds the maximum size of {settings.max_file_size_mb} MB.")
        worker = _analysis_executor.submit(
            screen_resume_bytes, content, resume_file.filename or "", job_description, embedder,
        )
    except Exception:
        _analysis_gate.release()
        raise
    worker.add_done_callback(_release_analysis_slot)
    try:
        return await asyncio.wait_for(asyncio.wrap_future(worker), timeout=settings.analyze_timeout_seconds)
    except asyncio.TimeoutError as error:
        raise HTTPException(status_code=504, detail="Screening timed out. Please retry.") from error


@app.post("/api/org/report/pdf")
def organization_report_pdf(payload: OrganizationReportRequest) -> Response:
    """Render recruiter-provided score summaries as an in-memory PDF."""
    _enter_career_slot()
    try:
        content = render_organization_report(payload)
        return Response(
            content=content, media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="recruitment-report.pdf"'},
        )
    finally:
        _analysis_gate.release()


@app.post("/api/builder/extract", response_model=BuilderDraft)
async def builder_extract(
    resume_file: UploadFile | None = File(default=None),
    job_description: str = Form(...),
) -> BuilderDraft:
    """Return an editable draft and deterministic missing-information checklist."""
    if not 100 <= len(job_description) <= 10_000:
        raise HTTPException(status_code=400, detail="Job description must be 100 to 10,000 characters.")
    if not _analysis_gate.try_acquire():
        raise HTTPException(status_code=503, detail="Analysis capacity is busy. Try again shortly.", headers={"Retry-After": str(RETRY_AFTER_BUSY_SECONDS)})
    try:
        content = None
        filename = ""
        if resume_file is not None:
            content = await resume_file.read(settings.max_file_size_bytes + 1)
            filename = resume_file.filename or ""
            if len(content) > settings.max_file_size_bytes:
                raise FileTooLargeError(f"File exceeds the maximum size of {settings.max_file_size_mb} MB.")
        worker = _analysis_executor.submit(extract_builder_draft, content, filename, job_description)
    except Exception:
        _analysis_gate.release()
        raise
    worker.add_done_callback(_release_analysis_slot)
    try:
        return await asyncio.wait_for(asyncio.wrap_future(worker), timeout=settings.analyze_timeout_seconds)
    except asyncio.TimeoutError as error:
        raise HTTPException(status_code=504, detail="Resume extraction timed out. Please retry.") from error


@app.post("/api/builder/generate", response_model=BuilderGenerateResponse)
def builder_generate(
    payload: BuilderGenerateRequest,
    llm_client: JSONLLMClient | None = Depends(get_llm_client),
) -> BuilderGenerateResponse:
    """Make one optional Gemini call and safely fall back to supplied facts."""
    _enter_career_slot()
    try:
        fallback = build_resume_fallback(payload.draft, payload.job_description, payload.target_title)
        if not _llm_enabled(llm_client):
            return BuilderGenerateResponse(resume=fallback, source="rule")
        prompt = BUILDER_PROMPT.format(
            draft=serialize_prompt_data(payload.draft.model_dump()),
            target_title=serialize_prompt_data(payload.target_title),
            job_description=serialize_prompt_data(payload.job_description),
        )
        try:
            raw = llm_client.generate_json(prompt, BUILDER_JSON_SCHEMA)
            resume = validate_generated_resume(raw, payload.draft, payload.job_description, payload.target_title)
            if resume is not None:
                return BuilderGenerateResponse(resume=resume, source="llm")
        except Exception:
            pass
        return BuilderGenerateResponse(resume=fallback, source="rule")
    finally:
        _analysis_gate.release()


@app.post("/api/builder/pdf")
def builder_pdf(payload: BuilderPdfRequest) -> Response:
    """Return the user's currently edited resume as an in-memory PDF."""
    _enter_career_slot()
    try:
        return Response(
            content=render_resume_pdf(payload.resume, payload.template), media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="resume.pdf"'},
        )
    finally:
        _analysis_gate.release()


def _release_analysis_slot(_worker: Future[AnalyzeResponse]) -> None:
    """Release capacity only after the worker has truly stopped consuming resources."""
    _analysis_gate.release()


def _analyze_bytes(
    content: bytes,
    filename: str,
    job_description: str,
    embedder: Embedder,
    llm_client: LLMClient | None,
    request_id: str,
) -> AnalyzeResponse:
    """Run the existing extraction and scoring pipeline on in-memory input bytes."""
    resume_text, extraction_source = extract_text_with_source(content, filename)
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
    structure, structure_breakdown = structure_quality_score(
        sections_found, profile, date_ranges, resume_text
    )
    overall, component_scores = calculate_overall_score(keyword, semantic, structure)

    resume_match_set = {skill.casefold() for skill in resume_skills}
    matched = [skill for skill in jd_skills if skill.casefold() in resume_match_set]
    missing = [skill for skill in jd_skills if skill.casefold() not in resume_match_set]
    skill_evidence = {
        skill: [section_name for section_name, section_text in sections.items()
                if skill.casefold() in {found.casefold() for found in extract_skills(section_text)}]
        for skill in matched
    }
    skill_evidence = {skill: names for skill, names in skill_evidence.items() if names}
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
    suggestions = get_suggestions(
        analysis_data,
        llm_client,
        enabled=settings.enable_llm,
        request_id=request_id,
    )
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
        skill_evidence=skill_evidence,
    )


def _enter_career_slot() -> None:
    """Acquire the shared bounded analysis gate or return the established busy error."""
    if not _analysis_gate.try_acquire():
        raise HTTPException(
            status_code=503,
            detail="Analysis capacity is busy. Try again shortly.",
            headers={"Retry-After": str(RETRY_AFTER_BUSY_SECONDS)},
        )


def _llm_enabled(client: JSONLLMClient | None) -> bool:
    """Require both server configuration and an injected provider client."""
    return settings.enable_llm and bool(settings.gemini_api_key) and client is not None


@app.post("/api/career/roadmap", response_model=CareerRoadmap)
def career_roadmap(
    payload: CareerRoadmapRequest,
    llm_client: JSONLLMClient | None = Depends(get_llm_client),
) -> CareerRoadmap:
    """Return a deterministic roadmap or one optional schema-constrained Gemini result."""
    _enter_career_slot()
    try:
        fallback = build_roadmap_fallback(payload.context, payload.goal, payload.weeks)
        if not _llm_enabled(llm_client):
            return fallback
        prompt = ROADMAP_PROMPT.format(
            context_json=serialize_prompt_data(payload.context.model_dump()),
            goal=serialize_prompt_data(payload.goal or ""),
            weeks=payload.weeks,
        )
        try:
            result = llm_client.generate_json(prompt, ROADMAP_JSON_SCHEMA)
            return validate_llm_roadmap(result, payload.context, payload.weeks) or fallback
        except Exception:
            return fallback
    finally:
        _analysis_gate.release()


@app.post("/api/career/roadmap/pdf")
def career_roadmap_pdf(payload: CareerRoadmapPdfRequest) -> Response:
    """Render a validated roadmap as a downloadable in-memory PDF."""
    _enter_career_slot()
    try:
        content = render_roadmap_pdf(payload.roadmap, payload.goal)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="roadmap.pdf"'},
        )
    finally:
        _analysis_gate.release()


@app.post("/api/career/chat", response_model=CareerChatResponse)
def career_chat(
    payload: CareerChatRequest,
    llm_client: JSONLLMClient | None = Depends(get_llm_client),
) -> CareerChatResponse:
    """Answer one chat turn with one optional Gemini call and deterministic fallback."""
    _enter_career_slot()
    try:
        fallback = answer_chat_fallback(payload.context, payload.message)
        if not _llm_enabled(llm_client):
            return CareerChatResponse(answer=fallback, source="rule")
        history_json = serialize_prompt_data([item.model_dump() for item in payload.history])
        roadmap_json = serialize_prompt_data(payload.roadmap.model_dump() if payload.roadmap else None)
        prompt = CHAT_PROMPT.format(
            context_json=serialize_prompt_data(payload.context.model_dump()),
            history_json=history_json,
            roadmap_json=roadmap_json,
            message=serialize_prompt_data(payload.message),
        )
        try:
            result = llm_client.generate_json(prompt, CHAT_JSON_SCHEMA)
            answer = validate_llm_chat_answer(result, payload.context)
            if answer:
                return CareerChatResponse(answer=answer, source="llm")
        except Exception:
            pass
        return CareerChatResponse(answer=fallback, source="rule")
    finally:
        _analysis_gate.release()
