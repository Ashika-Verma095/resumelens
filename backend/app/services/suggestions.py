"""Rule-first resume suggestions with optional privacy-filtered Gemini support."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import logging
import math
import re
import time
from typing import Any, Protocol

import httpx
from pydantic import ValidationError

from app.config import settings
from app.schemas import Suggestion
from app.services.keywords import extract_skills
from app.services.suggestion_prompt import SUGGESTION_PROMPT_TEMPLATE

logger = logging.getLogger(__name__)

MAX_SUGGESTIONS = 8
MAX_LLM_RESUME_CHARS = 6000
MAX_GEMINI_ATTEMPTS = 3
MAX_GEMINI_TOTAL_TIMEOUT_SECONDS = 30.0
BASE_RETRY_DELAY_SECONDS = 0.25
MAX_RETRY_AFTER_SECONDS = 2.0
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_RETRYABLE_NETWORK_ERRORS = (
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.RemoteProtocolError,
)
_PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
_EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+", re.I)
_MARKDOWN_RE = re.compile(r"[*_`#>~]")


class LLMClient(Protocol):
    """Swappable interface for a suggestion generation provider."""

    def generate_suggestions(self, payload: Mapping[str, Any]) -> list[Suggestion]:
        """Return validated suggestions for a minimized analysis payload."""


class GeminiRequestError(RuntimeError):
    """Safe provider failure metadata without the response body or request content."""

    def __init__(self, attempts: int, status_code: int | None, provider_code: str) -> None:
        self.attempts = attempts
        self.status_code = status_code
        self.provider_code = provider_code
        status = f"HTTP {status_code}" if status_code is not None else "network error"
        super().__init__(f"Gemini request failed after {attempts} attempt(s): {status} ({provider_code}).")


def _safe_provider_code(response: httpx.Response) -> str:
    """Extract only Google's short error status/code, never its potentially echoed message."""
    try:
        body = response.json()
    except (ValueError, json.JSONDecodeError):
        return "UNKNOWN_PROVIDER_ERROR"
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return "UNKNOWN_PROVIDER_ERROR"
    value = error.get("status") or error.get("code")
    if not isinstance(value, (str, int)):
        return "UNKNOWN_PROVIDER_ERROR"
    if isinstance(value, int):
        return f"GOOGLE_{value}"
    code = str(value).upper()
    return code if re.fullmatch(r"[A-Z][A-Z0-9_]{0,39}", code) else "UNKNOWN_PROVIDER_ERROR"


def _parse_retry_after(value: str | None) -> float | None:
    """Parse delta-seconds or an HTTP date and cap it to a short bounded delay."""
    if not value:
        return None
    try:
        seconds = float(value.strip())
    except ValueError:
        try:
            retry_time = parsedate_to_datetime(value)
            if retry_time.tzinfo is None:
                retry_time = retry_time.replace(tzinfo=timezone.utc)
            seconds = (retry_time - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return None
    if not math.isfinite(seconds):
        return None
    if seconds < 0:
        return None
    return min(seconds, MAX_RETRY_AFTER_SECONDS)


class GeminiClient:
    """Gemini REST client with bounded retries for temporary failures."""

    def __init__(self, api_key: str, model: str, timeout_seconds: float = 10.0) -> None:
        self._api_key = api_key
        self._model = model
        safe_timeout = timeout_seconds if math.isfinite(timeout_seconds) else 10.0
        self._timeout_seconds = min(MAX_GEMINI_TOTAL_TIMEOUT_SECONDS, max(0.1, safe_timeout))

    def generate_suggestions(self, payload: Mapping[str, Any]) -> list[Suggestion]:
        """Call Gemini and retain the existing strict suggestion validation path."""
        prompt = SUGGESTION_PROMPT_TEMPLATE.format(
            job_terms_json=_safe_json(
                {key: payload.get(key, []) for key in ("matched_keywords", "missing_keywords")},
            ),
            metadata_json=_safe_json(
                {key: payload.get(key) for key in ("sections_found", "sections_missing", "scores", "overall_score")},
            ),
            resume_sections_json=_safe_json(payload.get("resume_sections", {})),
        )
        data = self._generate_json(prompt, _suggestion_json_schema(), MAX_GEMINI_ATTEMPTS)
        return validate_llm_suggestions(json.dumps(data), payload.get("missing_keywords", []))

    def generate_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Request one schema-constrained JSON object with exactly one HTTP attempt."""
        return self._generate_json(prompt, schema, 1)

    def _generate_json(
        self, prompt: str, schema: dict[str, Any], max_attempts: int,
    ) -> dict[str, Any]:
        """Use the shared bounded Gemini transport with a caller-selected attempt cap."""
        endpoint = "https://generativelanguage.googleapis.com/v1beta/interactions"
        request_payload = {
            "model": self._model,
            "input": prompt,
            "store": False,
            "generation_config": {"max_output_tokens": 1800},
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": schema,
            },
        }
        headers = {"x-goog-api-key": self._api_key}
        deadline = time.monotonic() + self._timeout_seconds
        last_status: int | None = None
        last_code = "TIME_BUDGET_EXHAUSTED"
        attempts = 0

        for attempt in range(1, max_attempts + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            attempts = attempt
            try:
                response = httpx.post(
                    endpoint,
                    headers=headers,
                    json=request_payload,
                    timeout=remaining,
                )
            except _RETRYABLE_NETWORK_ERRORS as error:
                last_status = None
                last_code = type(error).__name__
                if attempt == max_attempts:
                    break
                self._wait_before_retry(attempt, deadline)
                continue

            last_status = response.status_code
            if not 200 <= response.status_code < 300:
                last_code = _safe_provider_code(response)
                if response.status_code not in RETRYABLE_STATUS_CODES:
                    raise GeminiRequestError(attempt, response.status_code, last_code)
                if attempt == max_attempts:
                    break
                retry_after = response.headers.get("Retry-After")
                self._wait_before_retry(attempt, deadline, retry_after)
                continue

            data = response.json()
            if data.get("status") not in (None, "completed"):
                raise ValueError("Gemini interaction did not complete.")
            text = "".join(
                part.get("text", "")
                for step in data.get("steps", [])
                if step.get("type") == "model_output"
                for part in step.get("content", [])
                if part.get("type") == "text"
            )
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError("Gemini did not return a JSON object.")
            return parsed

        raise GeminiRequestError(attempts, last_status, last_code)

    def _wait_before_retry(
        self, attempt: int, deadline: float, retry_after: str | None = None,
    ) -> None:
        """Sleep for capped Retry-After or exponential backoff within the total budget."""
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        retry_delay = _parse_retry_after(retry_after)
        backoff = BASE_RETRY_DELAY_SECONDS * (2 ** (attempt - 1))
        delay = retry_delay if retry_delay is not None else backoff
        time.sleep(min(delay, MAX_RETRY_AFTER_SECONDS, remaining))


def _suggestion_json_schema() -> dict[str, Any]:
    """Return Gemini's constrained JSON response schema for suggestion objects."""
    return {
        "type": "object",
        "properties": {
            "suggestions": {
                "type": "array",
                "maxItems": 8,
                "items": {
                    "type": "object",
                    "properties": {
                        "priority": {"type": "string", "enum": ["high", "medium", "low"]},
                        "category": {
                            "type": "string",
                            "enum": ["keywords", "sections", "structure", "experience", "formatting", "content"],
                        },
                        "text": {"type": "string"},
                    },
                    "required": ["priority", "category", "text"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["suggestions"],
        "additionalProperties": False,
    }


def build_rule_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Build deterministic, conditional suggestions from known analysis fields."""
    suggestions: list[Suggestion] = []
    suggestions.extend(_keyword_suggestions(analysis))
    suggestions.extend(_section_suggestions(analysis))
    suggestions.extend(_structure_suggestions(analysis))
    suggestions.extend(_warning_suggestions(analysis))
    suggestions.extend(_experience_suggestions(analysis))
    return _sort_and_dedupe(suggestions)[:MAX_SUGGESTIONS]


def _keyword_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Suggest evidence-based additions for the first few missing catalog skills."""
    return [
        Suggestion(
            priority="high" if index < 2 else "medium",
            category="keywords",
            text=f"If you have experience with {skill}, add it to your skills or experience section with a concrete example.",
            source="rule",
        )
        for index, skill in enumerate(_values(analysis, "missing_keywords")[:4])
    ]


def _section_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Recommend missing core sections without assuming the candidate's history."""
    labels = {
        "summary": "a concise professional summary",
        "skills": "a clearly grouped skills section",
        "experience": "an experience section with role context and dates",
        "education": "an education section",
        "projects": "a projects section with relevant work samples",
    }
    result = []
    for section in _values(analysis, "sections_missing"):
        label = labels.get(section.casefold())
        if label:
            result.append(Suggestion(
                priority="medium", category="sections",
                text=f"Add {label} if it applies to your background.", source="rule",
            ))
    return result


def _structure_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Report concrete contact, date, bullet, and length gaps from the score breakdown."""
    return [
        *_name_suggestions(analysis),
        *_contact_suggestions(analysis),
        *_date_suggestions(analysis),
        *_bullet_suggestions(analysis),
        *_length_suggestions(analysis),
    ]


def _name_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Suggest a name heading only when profile extraction did not find one."""
    profile = _mapping(analysis.get("candidate_profile"))
    if not profile.get("name"):
        return [_rule("medium", "structure", "Add your name near the top of the resume.")]
    return []


def _contact_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Suggest missing email or phone details from the extracted profile."""
    profile = _mapping(analysis.get("candidate_profile"))
    missing_contact = [label for key, label in (("email", "email"), ("phone", "phone number")) if not profile.get(key)]
    if missing_contact:
        joined = " and ".join(missing_contact)
        return [_rule("high", "structure", f"Add a reliable contact {joined} so employers can reach you.")]
    return []


def _date_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Suggest dates when the structure breakdown found no dated experience."""
    breakdown = _mapping(analysis.get("structure_breakdown"))
    if not breakdown.get("experience_dates"):
        return [_rule("medium", "experience", "Add clear dates to experience entries where dates are known.")]
    return []


def _bullet_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Suggest bullets when the structure breakdown found none."""
    breakdown = _mapping(analysis.get("structure_breakdown"))
    if not breakdown.get("bullets"):
        return [_rule("low", "formatting", "Use concise bullet points for relevant accomplishments where appropriate.")]
    return []


def _length_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Suggest expansion or concision using the measured word count thresholds."""
    breakdown = _mapping(analysis.get("structure_breakdown"))
    words = breakdown.get("word_count")
    if isinstance(words, int) and words < 250:
        return [_rule("medium", "content", "The resume is brief; add relevant details about skills, projects, or experience where accurate.")]
    if isinstance(words, int) and words > 1000:
        return [_rule("medium", "content", "The resume is lengthy; prioritize the most relevant evidence and remove repetition.")]
    return []


def _warning_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Turn generic parser warnings and low-confidence email into safe advice."""
    return [*_email_confidence_suggestions(analysis), *_layout_warning_suggestions(analysis)]


def _email_confidence_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Suggest a manual email check only when extraction reports low confidence."""
    profile = _mapping(analysis.get("candidate_profile"))
    if profile.get("email_confidence") == "low":
        return [_rule("high", "structure", "Double-check the email address for accuracy; it was not automatically corrected.")]
    return []


def _layout_warning_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Recommend checking section placement when generic layout warnings exist."""
    if _values(analysis, "warnings"):
        return [_rule("medium", "formatting", "Review the placement of dated role entries and confirm each date appears under the intended section.")]
    return []


def _experience_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Suggest context for a reliable short experience estimate only."""
    months = analysis.get("experience_months_estimate")
    if isinstance(months, int) and 0 < months < 12:
        return [_rule("low", "experience", "For a short experience history, include relevant projects, internships, or coursework if applicable.")]
    return []


def _rule(priority: str, category: str, text: str) -> Suggestion:
    """Construct a typed rule-sourced suggestion."""
    return Suggestion(priority=priority, category=category, text=text, source="rule")  # type: ignore[arg-type]


def get_suggestions(
    analysis: Mapping[str, Any],
    llm_client: LLMClient | None,
    *,
    enabled: bool | None = None,
    request_id: str | None = None,
) -> list[Suggestion]:
    """Build rules first, then safely merge optional LLM output with fallback."""
    rules = build_rule_suggestions(analysis)
    use_llm = settings.enable_llm if enabled is None else enabled
    if not use_llm or llm_client is None:
        return rules
    try:
        payload = build_llm_payload(analysis)
        llm_items = llm_client.generate_suggestions(payload)
    except GeminiRequestError as error:
        logger.warning(
            "Gemini request failed request_id=%s attempts=%d status=%s provider_code=%s; using rule-based suggestions.",
            request_id or "unassigned", error.attempts, error.status_code, error.provider_code,
        )
        return rules
    except Exception:
        # Deliberately omit exception details: provider errors can contain request data.
        logger.warning(
            "Gemini suggestion request failed request_id=%s; returning rule-based suggestions.",
            request_id or "unassigned",
        )
        return rules
    high_priority_rules = [item for item in rules if item.priority == "high"]
    other_rules = [item for item in rules if item.priority != "high"]
    return _sort_and_dedupe([*high_priority_rules, *llm_items, *other_rules])[:MAX_SUGGESTIONS]


def build_llm_payload(analysis: Mapping[str, Any]) -> dict[str, Any]:
    """Select only allowed analysis data and redact personal data from resume sections."""
    profile = _mapping(analysis.get("candidate_profile"))
    sections = _mapping(analysis.get("resume_sections"))
    redacted_sections = redact_resume_sections(sections, profile)
    return {
        "matched_keywords": _values(analysis, "matched_keywords"),
        "missing_keywords": _values(analysis, "missing_keywords"),
        "sections_found": _values(analysis, "sections_found"),
        "sections_missing": _values(analysis, "sections_missing"),
        "scores": _mapping(analysis.get("score_breakdown")),
        "overall_score": analysis.get("overall_score"),
        "resume_sections": redacted_sections,
    }


def redact_resume_sections(
    sections: Mapping[str, Any], profile: Mapping[str, Any],
) -> dict[str, str]:
    """Redact identity/contact data and cap text sent to the third-party provider."""
    result: dict[str, str] = {}
    remaining = MAX_LLM_RESUME_CHARS
    for name, value in sections.items():
        if not isinstance(value, str) or not value:
            continue
        if name.casefold() == "contact":
            redacted = "[REDACTED CONTACT SECTION]"
        else:
            redacted = value
            for key in ("name", "email", "phone", "address"):
                personal = profile.get(key)
                if isinstance(personal, str) and personal.strip():
                    parts = [personal.strip()]
                    if key == "address":
                        parts.extend(part.strip() for part in personal.split(",") if part.strip())
                    for part in sorted(set(parts), key=len, reverse=True):
                        redacted = re.sub(re.escape(part), f"[REDACTED {key.upper()}]", redacted, flags=re.I)
            links = profile.get("links")
            if isinstance(links, Mapping):
                for link in links.values():
                    if isinstance(link, str) and link:
                        redacted = re.sub(re.escape(link), "[REDACTED LINK]", redacted, flags=re.I)
            redacted = _EMAIL_RE.sub("[REDACTED EMAIL]", redacted)
            redacted = _PHONE_RE.sub("[REDACTED PHONE]", redacted)
            redacted = _URL_RE.sub("[REDACTED LINK]", redacted)
            redacted = _redact_address_lines(redacted)
        if remaining <= 0:
            break
        redacted = redacted[:remaining]
        result[str(name)] = redacted
        remaining -= len(redacted)
    return result


def _redact_address_lines(text: str) -> str:
    """Conservatively remove lines that look like street or postal addresses."""
    address_markers = re.compile(
        r"\b(?:street|st\.|road|rd\.|avenue|ave\.|lane|ln\.|drive|dr\.|boulevard|blvd\.)\b",
        re.I,
    )
    postal_line = re.compile(r"^\s*[^\n,]+,\s*[^\n,]+,?\s+\d{5,6}\s*$")
    return "\n".join(
        "[REDACTED ADDRESS]" if address_markers.search(line) or postal_line.match(line) else line
        for line in text.splitlines()
    )


def validate_llm_suggestions(raw_json: str, missing_keywords: Sequence[str]) -> list[Suggestion]:
    """Strictly validate provider JSON, sanitize display text, and enforce keyword scope."""
    parsed = json.loads(raw_json)
    if not isinstance(parsed, dict) or set(parsed) != {"suggestions"}:
        raise ValueError("Suggestion JSON contains unexpected fields.")
    items = parsed.get("suggestions")
    if not isinstance(items, list):
        raise ValueError("Suggestion JSON must contain a list.")
    allowed_missing = {str(item).casefold() for item in missing_keywords}
    valid: list[Suggestion] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if set(item) - {"priority", "category", "text"}:
            continue
        try:
            raw_text = item.get("text")
            if not isinstance(raw_text, str):
                continue
            cleaned = _clean_model_text(raw_text)
            if not cleaned:
                continue
            mentioned_skills = {skill.casefold() for skill in extract_skills(cleaned)}
            if mentioned_skills - allowed_missing:
                continue
            fields = {key: item[key] for key in ("priority", "category") if key in item}
            valid.append(Suggestion(**fields, text=cleaned, source="llm"))
        except (ValidationError, TypeError, KeyError):
            continue
    valid = _sort_and_dedupe(valid)
    if items and not valid:
        raise ValueError("Gemini did not return any valid suggestions.")
    return valid[:8]


def _clean_model_text(text: str) -> str:
    """Remove Markdown and URLs, normalize whitespace, and clamp to the schema limit."""
    text = _URL_RE.sub("", text)
    text = _MARKDOWN_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip()[:300].strip()


def _safe_json(value: Any) -> str:
    """Serialize data while preventing resume text from closing prompt delimiters."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e")


def _sort_and_dedupe(items: Sequence[Suggestion]) -> list[Suggestion]:
    """Sort by priority while preserving order, removing normalized duplicate text."""
    result: list[Suggestion] = []
    seen: set[str] = set()
    for item in sorted(items, key=lambda suggestion: _PRIORITY_ORDER[suggestion.priority]):
        key = re.sub(r"[^a-z0-9]+", " ", item.text.casefold()).strip()
        if key not in seen:
            result.append(item)
            seen.add(key)
    return result


def _values(data: Mapping[str, Any], key: str) -> list[str]:
    """Return a string list from an analysis mapping."""
    value = data.get(key, [])
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _mapping(value: Any) -> Mapping[str, Any]:
    """Return a mapping or an empty mapping for an absent optional field."""
    return value if isinstance(value, Mapping) else {}


def configured_gemini_client() -> GeminiClient | None:
    """Create a provider client only when an API key is configured."""
    if not settings.gemini_api_key:
        return None
    return GeminiClient(settings.gemini_api_key, settings.gemini_model, settings.llm_timeout_seconds)
