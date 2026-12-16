"""Rule-first resume suggestions with optional privacy-filtered Gemini support."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import json
import logging
import re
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
_PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
_EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+", re.I)
_MARKDOWN_RE = re.compile(r"[*_`#>~]")


class LLMClient(Protocol):
    """Swappable interface for a suggestion generation provider."""

    def generate_suggestions(self, payload: Mapping[str, Any]) -> list[Suggestion]:
        """Return validated suggestions for a minimized analysis payload."""


class GeminiClient:
    """One-shot Gemini REST client using the existing httpx dependency."""

    def __init__(self, api_key: str, model: str, timeout_seconds: float = 10.0) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds

    def generate_suggestions(self, payload: Mapping[str, Any]) -> list[Suggestion]:
        """Call Gemini's stateless Interactions REST endpoint once and parse JSON."""
        prompt = SUGGESTION_PROMPT_TEMPLATE.format(
            job_terms_json=_safe_json(
                {key: payload.get(key, []) for key in ("matched_keywords", "missing_keywords")},
            ),
            metadata_json=_safe_json(
                {key: payload.get(key) for key in ("sections_found", "sections_missing", "scores", "overall_score")},
            ),
            resume_sections_json=_safe_json(payload.get("resume_sections", {})),
        )
        endpoint = "https://generativelanguage.googleapis.com/v1beta/interactions"
        response = httpx.post(
            endpoint,
            headers={"x-goog-api-key": self._api_key},
            json={
                "model": self._model,
                "input": prompt,
                "store": False,
                "generation_config": {"max_output_tokens": 1800},
                "response_format": {
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": _suggestion_json_schema(),
                },
            },
            timeout=self._timeout_seconds,
        )
        response.raise_for_status()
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
        return validate_llm_suggestions(text, payload.get("missing_keywords", []))


def _suggestion_json_schema() -> dict[str, Any]:
    """Return Gemini's constrained JSON response schema for suggestion objects."""
    return {
        "type": "object",
        "properties": {
            "suggestions": {
                "type": "array",
                "minItems": 5,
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
    suggestions.extend(_analysis_quality_suggestions(analysis))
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


def _analysis_quality_suggestions(analysis: Mapping[str, Any]) -> list[Suggestion]:
    """Offer broadly applicable but analysis-grounded ways to present existing evidence."""
    result: list[Suggestion] = []
    sections = {value.casefold() for value in _values(analysis, "sections_found")}
    profile = _mapping(analysis.get("candidate_profile"))
    score = _mapping(analysis.get("score_breakdown"))
    if _values(analysis, "matched_keywords"):
        result.append(_rule("low", "content", "Connect matched skills to accurate examples in your existing experience or project descriptions."))
    if profile.get("email") or profile.get("phone"):
        result.append(_rule("low", "formatting", "Keep contact details in a simple text header that can be selected and copied."))
    if sections:
        result.append(_rule("low", "formatting", "Use consistent, standard headings for the resume sections detected by the analyzer."))
    if "skills" in sections:
        result.append(_rule("low", "keywords", "Group related skills under clear labels to make the existing skills easier to scan."))
    if "summary" in sections:
        result.append(_rule("low", "content", "Keep the summary focused on strengths supported by the experience, skills, and project details below."))
    if "experience" in sections:
        result.append(_rule("low", "experience", "For relevant experience entries, state the context, action, and outcome where accurate."))
    if score.get("keyword_match") is not None:
        result.append(_rule("low", "keywords", "Keep important skills in context as well as in the skills list, using only claims you can support."))
    return result


def _rule(priority: str, category: str, text: str) -> Suggestion:
    """Construct a typed rule-sourced suggestion."""
    return Suggestion(priority=priority, category=category, text=text, source="rule")  # type: ignore[arg-type]


def get_suggestions(
    analysis: Mapping[str, Any],
    llm_client: LLMClient | None,
    *,
    enabled: bool | None = None,
) -> list[Suggestion]:
    """Build rules first, then safely merge optional LLM output with fallback."""
    rules = build_rule_suggestions(analysis)
    use_llm = settings.enable_llm if enabled is None else enabled
    if not use_llm or llm_client is None:
        return rules
    try:
        payload = build_llm_payload(analysis)
        llm_items = llm_client.generate_suggestions(payload)
    except Exception:
        # Deliberately omit exception details: provider errors can contain request data.
        logger.warning("Gemini suggestion request failed; returning rule-based suggestions.")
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
    if isinstance(parsed, dict) and set(parsed) != {"suggestions"}:
        raise ValueError("Suggestion JSON contains unexpected fields.")
    items = parsed.get("suggestions") if isinstance(parsed, dict) else parsed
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
    if len(valid) < 5:
        raise ValueError("Gemini did not return 5 to 8 valid suggestions.")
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
