"""Pure rule fallbacks and validation for stateless career-agent requests."""

from __future__ import annotations

import json
import math
import re
from typing import Any, Protocol

from pydantic import ValidationError

from app.schemas import AgentContext, CareerRoadmap, RoadmapPhase
from app.services.keywords import extract_skills, get_skill_category


class JSONLLMClient(Protocol):
    """Minimal injected interface for a single structured Gemini generation."""

    def generate_json(self, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Return one JSON object or raise on provider/validation failure."""

_URL_PATTERN = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_MARKDOWN_PATTERN = re.compile(r"[*_`#>~\[\]()]" )


def build_roadmap_fallback(context: AgentContext, goal: str | None, weeks: int) -> CareerRoadmap:
    """Build a deterministic, bounded roadmap from detected gaps and sections."""
    if not 2 <= weeks <= 26:
        raise ValueError("weeks must be between 2 and 26.")
    skills = context.missing_keywords[:12]
    if not skills:
        actions = [
            f"Add a concise {section} section if it reflects your background."
            for section in context.sections_missing[:3]
        ]
        if not actions:
            actions = ["No catalog skill gaps or missing core sections were detected; review the analysis for context."]
        deliverables = _phase_deliverables([], weeks, "projects" in context.sections_missing, True)
        return CareerRoadmap(phases=[RoadmapPhase(
            title="Polish and evidence", weeks_label=f"Weeks 1-{weeks}", skills=[],
            actions=actions[:3], project_idea="Review the resume against the target role and strengthen evidence where accurate.",
            deliverables=deliverables,
            milestone=f"Complete {len(deliverables)} deliverables and review the resulting evidence.",
        )], source="rule")

    phase_count = max(2, min(4, math.ceil(len(skills) / 3)))
    base, extra = divmod(len(skills), phase_count)
    groups: list[list[str]] = []
    cursor = 0
    for index in range(phase_count):
        count = base + (1 if index < extra else 0)
        groups.append(skills[cursor:cursor + count])
        cursor += count

    phases: list[RoadmapPhase] = []
    week_start = 1
    for index, group in enumerate(groups):
        phase_weeks = weeks // phase_count + (1 if index < weeks % phase_count else 0)
        week_end = week_start + phase_weeks - 1
        skills_label = ", ".join(group) if group else skills[-1]
        actions = [f"Learn the fundamentals of {skill} from its official documentation." for skill in group]
        if group:
            actions.append(
                f"Build a small project that uses {' and '.join(group[:2])} if you want to show hands-on use."
            )
        else:
            actions.append(f"Practice applying {skills_label} in a small, reviewable project if useful.")
        if goal and index == 0:
            actions.append("Connect this practice to your stated goal, using examples that accurately reflect your work.")
        deliverables = _phase_deliverables(
            group, phase_weeks, "projects" in context.sections_missing, index == len(groups) - 1,
        )
        phases.append(RoadmapPhase(
            title=f"Build foundations: {', '.join(group) if group else skills_label}"[:80],
            weeks_label=f"Weeks {week_start}-{week_end}", skills=group,
            actions=actions[:3],
            project_idea=f"Create a small project demonstrating practical use of {skills_label}."[:200],
            deliverables=deliverables,
            milestone=f"Complete {len(deliverables)} deliverables and review the resulting evidence.",
        ))
        week_start = week_end + 1
    return CareerRoadmap(phases=phases, source="rule")


def validate_llm_roadmap(raw: str | dict[str, Any], context: AgentContext, weeks: int) -> CareerRoadmap | None:
    """Sanitize and validate model phases, retaining only supplied missing skills."""
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict) or set(data) != {"phases"} or not isinstance(data.get("phases"), list):
        return None
    if not 2 <= weeks <= 26:
        return None

    allowed = {skill.casefold(): skill for skill in context.missing_keywords}
    source_phases: list[dict[str, Any]] = []
    for phase in data["phases"][:6]:
        required_keys = {"title", "weeks_label", "skills", "actions", "project_idea"}
        allowed_keys = required_keys | {"deliverables", "milestone"}
        if not isinstance(phase, dict) or not required_keys.issubset(phase) or not set(phase).issubset(allowed_keys):
            continue
        if not isinstance(phase.get("skills"), list) or not isinstance(phase.get("actions"), list):
            continue
        skills = [allowed[item.casefold()] for item in phase.get("skills", [])
                  if isinstance(item, str) and item.casefold() in allowed]
        actions = [_clean_model_text(item, 200) for item in phase.get("actions", []) if isinstance(item, str)]
        actions = [action for action in actions if action][:4]
        title = _clean_model_text(phase.get("title", ""), 80)
        project = _clean_model_text(phase.get("project_idea", ""), 200)
        if not title or not actions or not project:
            continue
        source_phases.append({
            "title": title, "weeks_label": "pending", "skills": list(dict.fromkeys(skills))[:3],
            "actions": actions, "project_idea": project,
            "deliverables": phase.get("deliverables", []),
            "milestone": phase.get("milestone", ""),
        })
    if not source_phases:
        return None

    phase_count = len(source_phases)
    fallback = build_roadmap_fallback(context, None, weeks)
    base, extra = divmod(weeks, phase_count)
    start = 1
    validated: list[RoadmapPhase] = []
    for index, phase in enumerate(source_phases):
        length = base + (1 if index < extra else 0)
        end = start + length - 1
        phase["weeks_label"] = f"Weeks {start}-{end}"
        is_final = index == phase_count - 1
        fallback_phase = fallback.phases[min(index, len(fallback.phases) - 1)]
        fallback_deliverables = _phase_deliverables(
            phase["skills"], length, "projects" in context.sections_missing, is_final,
        )
        supplied = phase.get("deliverables")
        cleaned = [_clean_model_text(item, 200) for item in supplied if isinstance(item, str)] if isinstance(supplied, list) else []
        cleaned = list(dict.fromkeys(item for item in cleaned if item))[:4]
        phase["deliverables"] = _complete_deliverables(
            cleaned, fallback_deliverables, "projects" in context.sections_missing, is_final,
        )
        milestone = _clean_model_text(phase.get("milestone", ""), 150)
        phase["milestone"] = milestone or fallback_phase.milestone
        start = end + 1
        try:
            validated.append(RoadmapPhase.model_validate(phase))
        except ValidationError:
            continue
    if not validated:
        return None
    return CareerRoadmap(phases=validated, source="llm")


def _phase_deliverables(
    skills: list[str], duration_weeks: int, projects_missing: bool, is_final: bool,
) -> list[str]:
    """Create category-based outputs and preserve mandatory project/resume milestones."""
    scale = max(1, round(duration_weeks / 4))
    skill_items = [_skill_deliverable(skill, scale) for skill in skills]
    if not skills:
        skill_items = ["Complete a short practice exercise and save a concise record of the result."]
    if is_final:
        limit = 1 if projects_missing else 3
        selected = skill_items[:limit]
        if projects_missing:
            selected.append("Build at least two small projects using the newly learned skills and document how to run them.")
        selected.append(
            "Rewrite the top 3 resume project or experience bullets with supportable measurable outcomes, then rerun ResumeLens."
        )
        return selected[:4]
    return skill_items[:4]


def _skill_deliverable(skill: str, scale: int) -> str:
    """Choose a practical deliverable from the curated skill category."""
    category = get_skill_category(skill)
    if category == "language":
        return f"Solve {20 * scale} beginner exercises in {skill} and organize the solutions for review."
    if category == "database":
        return f"Solve {30 * scale} SQL problems using {skill} and maintain notes on query patterns."
    if category == "backend":
        return f"Build a CRUD API with {skill}, input validation, and at least 5 tests."
    if category == "devops":
        return f"Containerize an API with {skill} and document the commands needed to run it."
    if category == "cloud":
        return f"Deploy a sample project with {skill} using an available free tier and document the steps."
    if category == "testing":
        return f"Add {skill} tests targeting at least 70% coverage for one practice project."
    if category == "data_ml":
        return f"Build an end-to-end {skill} notebook with a written conclusion and reproducible steps."
    if category == "soft_skill":
        return f"Draft 3 STAR-format achievement bullets using only experiences you can verify, focused on {skill}."
    if category == "methodology":
        return f"Apply {skill} to a small project and document the decisions and review outcomes."
    if category == "tools" and skill.casefold() == "ci/cd":
        return "Create a CI/CD pipeline that runs project tests on every push."
    if category == "frontend":
        return f"Build and document a small user-facing feature using {skill}."
    return f"Complete a small practice project using {skill} and document the steps and outcome."


def _complete_deliverables(
    supplied: list[str], fallback: list[str], projects_missing: bool, is_final: bool,
) -> list[str]:
    """Fill model omissions deterministically while retaining required final outputs."""
    result = supplied[:]
    for required in fallback:
        if is_final and (projects_missing or "rerun resumelens" in required.casefold()):
            marker = "at least two small projects" if "at least two small projects" in required.casefold() else "rerun resumelens"
            if not any(marker in item.casefold() for item in result):
                result.append(required)
    if not result:
        result.extend(fallback)
    if is_final:
        mandatory = [item for item in fallback if
                     "rerun resumelens" in item.casefold()
                     or (projects_missing and "at least two small projects" in item.casefold())]
        markers = ["rerun resumelens"] + (["at least two small projects"] if projects_missing else [])
        result = [item for item in result if not any(marker in item.casefold() for marker in markers)]
        result = result[:max(0, 4 - len(mandatory))] + mandatory
    return list(dict.fromkeys(result))[:4]


def _clean_model_text(value: Any, maximum: int) -> str:
    """Remove links and Markdown markers and clamp untrusted model text."""
    if not isinstance(value, str):
        return ""
    return _MARKDOWN_PATTERN.sub("", _URL_PATTERN.sub("", value)).strip()[:maximum].strip()


def serialize_prompt_data(value: Any) -> str:
    """JSON-encode untrusted prompt data while escaping tag delimiter characters."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")


def validate_llm_chat_answer(raw: dict[str, Any], context: AgentContext) -> str | None:
    """Sanitize a bounded answer while preserving a small safe Markdown subset."""
    if set(raw) != {"answer"} or not isinstance(raw.get("answer"), str):
        return None
    answer = _sanitize_chat_markdown(raw["answer"])
    if not answer:
        return None
    allowed = {skill.casefold() for skill in [*context.matched_keywords, *context.missing_keywords]}
    if any(skill.casefold() not in allowed for skill in extract_skills(answer)):
        return None
    return answer


def _sanitize_chat_markdown(value: str) -> str:
    """Remove active or embedded content and preserve limited textual Markdown."""
    answer = re.sub(r"```[\s\S]*?```|~~~[\s\S]*?~~~", "", value)
    answer = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", answer)
    answer = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", answer)
    answer = re.sub(r"<[^>]*>", "", answer)
    answer = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", answer)
    answer = re.sub(r"(?m)^\s*[-*+]\s+", "- ", answer)
    answer = _URL_PATTERN.sub("", answer).strip()
    if len(answer) > 2000:
        answer = answer[:2000]
        if "\n" in answer:
            answer = answer.rsplit("\n", 1)[0]
    return answer.strip()


def answer_chat_fallback(context: AgentContext, message: str) -> str:
    """Answer resume and general career questions without inventing candidate facts."""
    query = message.casefold()
    if (any(term in query for term in ("resume", "cv")) and any(term in query for term in (
        "structure", "template", "format", "layout", "outline",
    ))) or any(term in query for term in (
        "resume structure", "resume template", "resume format", "resume layout", "resume outline",
        "cv structure", "cv template", "cv format", "cv layout", "cv outline",
    )):
        return _resume_structure_table(context)
    if any(term in query for term in ("improve", "first", "priority", "prioritize")):
        parts = []
        if context.missing_keywords:
            parts.append(
                "If you have experience with " + ", ".join(context.missing_keywords[:3])
                + ", add accurate evidence; otherwise consider learning one gap at a time."
            )
        if context.sections_missing:
            parts.append(
                "The analysis did not find these sections: " + ", ".join(context.sections_missing[:3])
                + ". Add them only where they reflect your background."
            )
        return " ".join(parts) if parts else "No catalog skill gaps or missing core sections were detected. Review the evidence in your analysis."
    if any(term in query for term in ("score", "why", "explain my match")):
        return (
            f"Overall score: {context.overall_score}. Keyword match: {_score_text(context.keyword_match)}; "
            f"semantic similarity: {_score_text(context.semantic_similarity)}; "
            f"structure quality: {_score_text(context.structure_quality)}."
        )
    if any(term in query for term in ("roadmap", "learning plan", "study plan", "career plan")):
        return "Use the roadmap button to create a time-bounded plan from the detected skill gaps."
    for skill in context.matched_keywords:
        if re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", message, re.IGNORECASE):
            sections = context.skill_evidence.get(skill, [])
            if sections:
                return f"{skill} was detected in these resume sections: {', '.join(sections)}. This is a text match, not a verification of proficiency."
            return f"{skill} was detected as a matched skill, but the available summary has no section evidence for it."
    if any(term in query for term in ("interview", "mock interview", "interview question")):
        return "For interview preparation, choose a role-relevant topic, answer practice questions aloud, and use a clear situation, action, and result structure for experience examples. Review analysis gaps when they apply."
    if any(term in query for term in ("learn", "learning", "study", "practice", "technical")):
        return "Choose one topic, work through its fundamentals, then build a small project and write down what you learned. Use official documentation and practice exercises; connect the work to a target role when relevant."
    if any(term in query for term in ("resume", "cv", "cover letter", "bullet", "write")):
        return "Write concise, role-relevant bullets that describe your actual action and outcome. Add measurable details only when you can support them, and tailor the wording to the job description without claiming experience you do not have."
    if any(term in query for term in ("career", "job", "role", "application", "prepare")):
        return "For job preparation, identify the role's core requirements, compare them with your current experience, and prepare accurate examples that show how you work. Use analysis gaps when they apply."
    gaps = ", ".join(context.missing_keywords[:3]) or "none detected"
    return f"I can help with career preparation, interviews, learning plans, resume writing, or questions about this analysis. The current summary's top gaps are: {gaps}."


def _resume_structure_table(context: AgentContext) -> str:
    """Return a standard resume outline with status based only on section context."""
    aliases = {
        "contact": {"contact", "contact information", "personal details"},
        "summary": {"summary", "professional summary", "profile", "objective"},
        "skills": {"skills", "technical skills", "core competencies"},
        "experience": {"experience", "work experience", "employment", "internships"},
        "projects": {"projects", "academic projects", "personal projects"},
        "education": {"education", "academic background", "qualifications"},
        "certifications": {"certifications", "certificates", "licenses"},
    }
    found = {section.casefold() for section in context.sections_found}
    missing = {section.casefold() for section in context.sections_missing}
    rows = [
        ("Contact", "Name and professional contact details", "contact"),
        ("Professional Summary", "A short target-role summary grounded in your actual background", "summary"),
        ("Technical Skills", "Relevant skills you can support with evidence", "skills"),
        ("Experience / Internships", "Relevant responsibilities and outcomes; optional for freshers", "experience"),
        ("Projects", "Selected work, tools used, and outcomes", "projects"),
        ("Education", "Qualifications, institution, and completion details", "education"),
        ("Certifications", "Relevant completed certifications or courses", "certifications"),
    ]
    lines = ["| Section | What to include | Status |", "|---|---|---|"]
    missing_names: list[str] = []
    for title, guidance, canonical in rows:
        names = aliases[canonical]
        if found.intersection(names):
            status = "Found"
        elif canonical == "experience":
            status = "Not detected (optional for freshers)"
        elif missing.intersection(names):
            status = "Not detected"
            missing_names.append(title)
        else:
            status = "Not reported"
        lines.append(f"| {title} | {guidance} | {status} |")
    if missing_names:
        lines.extend(["", "For sections marked **Not detected**, add them only if you have relevant information. The analysis does not supply resume content."])
    return "\n".join(lines)


def _score_text(value: int | None) -> str:
    """Format an optional score without guessing a missing value."""
    return f"{value}/100" if value is not None else "not available"
