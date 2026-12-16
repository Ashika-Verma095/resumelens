"""FastAPI application entry point."""

from dataclasses import asdict
import logging
import re

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartParser
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings
from app.services.parser import (
    CorruptFileError,
    EmptyTextError,
    FileTooLargeError,
    UnsupportedFileTypeError,
    extract_text,
)
from app.services.keywords import compare_skills, extract_skills_from_section
from app.services.sections import detect_sections, get_section_status
from app.services.profile import extract_profile
from app.services.dates import estimate_experience_months, extract_date_ranges

logger = logging.getLogger(__name__)
app = FastAPI(title="ResumeLens API")

# Keep Starlette's upload spool in memory; the middleware bounds the raw request.
MultiPartParser.spool_max_size = float("inf")


class InMemoryUploadMiddleware:
    """Bound and buffer parse requests before multipart parsing can spool files."""

    def __init__(self, application: ASGIApp, max_body_bytes: int) -> None:
        self.application = application
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Replay a bounded request body from memory or return HTTP 413."""
        if scope["type"] != "http" or scope.get("path") not in {"/api/parse", "/api/dev/preview"}:
            await self.application(scope, receive, send)
            return

        body_messages: list[Message] = []
        total_bytes = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                body_messages.append(message)
                break
            total_bytes += len(message.get("body", b""))
            if total_bytes > self.max_body_bytes:
                response = JSONResponse(
                    status_code=413,
                    content={"error": "Request exceeds the maximum upload size."},
                )
                await response(scope, receive, send)
                return
            body_messages.append(message)
            if not message.get("more_body", False):
                break

        message_index = 0

        async def replay_body() -> Message:
            nonlocal message_index
            if message_index < len(body_messages):
                message = body_messages[message_index]
                message_index += 1
                return message
            return await receive()

        await self.application(scope, replay_body, send)


app.add_middleware(
    InMemoryUploadMiddleware,
    max_body_bytes=settings.max_file_size_bytes + 64 * 1024,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(UnsupportedFileTypeError)
@app.exception_handler(EmptyTextError)
@app.exception_handler(CorruptFileError)
async def bad_upload_handler(request: Request, error: Exception) -> JSONResponse:
    """Return parse errors using the API's stable JSON error shape."""
    return JSONResponse(status_code=400, content={"error": str(error)})


@app.exception_handler(FileTooLargeError)
async def oversized_upload_handler(request: Request, error: FileTooLargeError) -> JSONResponse:
    """Return oversized uploads as HTTP 413."""
    return JSONResponse(status_code=413, content={"error": str(error)})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    """Return request validation failures without FastAPI's default shape."""
    return JSONResponse(status_code=422, content={"error": "Invalid request."})


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, error: HTTPException) -> JSONResponse:
    """Keep explicit HTTP errors in the common response shape."""
    detail = error.detail if isinstance(error.detail, str) else "Request failed."
    return JSONResponse(status_code=error.status_code, content={"error": detail})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
    """Log unexpected failures and return a generic, non-leaking response."""
    logger.exception("Unhandled request error", exc_info=error)
    return JSONResponse(status_code=500, content={"error": "Internal server error."})


@app.get("/api/health")
def health() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}


@app.post("/api/parse")
# TODO: remove in Phase 3.
async def parse_resume_endpoint(resume_file: UploadFile = File(...)) -> dict[str, str | int]:
    """TODO: remove in Phase 3. Parse an uploaded resume for development."""
    content = await resume_file.read(settings.max_file_size_bytes + 1)
    text = extract_text(content, resume_file.filename or "")
    return {
        "filename": resume_file.filename or "",
        "char_count": len(text),
        "text": text,
    }


@app.post("/api/dev/preview")
# TODO: remove in Phase 3
async def dev_preview_endpoint(
    resume_file: UploadFile = File(...),
    job_description: str = Form(...),
) -> dict[str, object]:
    """TODO: remove in Phase 3. Preview profile, sections, dates, and skill matching."""
    content = await resume_file.read(settings.max_file_size_bytes + 1)
    resume_text = extract_text(content, resume_file.filename or "")
    sections = detect_sections(resume_text)
    sections_found, sections_missing = get_section_status(sections)
    date_ranges = extract_date_ranges(resume_text)
    profile = extract_profile(resume_text)
    skill_items = extract_skills_from_section(sections.get("skills", ""))
    return {
        "sections": {name: section_text[:200] for name, section_text in sections.items()},
        "sections_found": sections_found,
        "sections_missing": sections_missing,
        "profile": asdict(profile),
        "languages": _extract_language_items(sections.get("languages", "")),
        "date_ranges": [asdict(item) for item in date_ranges],
        "experience_months_estimate": estimate_experience_months(date_ranges),
        "skills": skill_items,
        **compare_skills(resume_text, job_description),
    }


def _extract_language_items(section_text: str) -> list[str]:
    """Split spoken-language section text into conservative visible entries."""
    items: list[str] = []
    for line in section_text.splitlines():
        line = re.sub(r"^\s*[-*•●▪◦‣]+\s*", "", line)
        items.extend(part.strip() for part in re.split(r"[,;|]+", line) if part.strip())
    return items
