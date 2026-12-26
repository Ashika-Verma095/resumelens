"""Pydantic response models for the analyze API."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


ContextString = Annotated[str, StringConstraints(max_length=60, strip_whitespace=True)]
ContextSkillEvidence = dict[ContextString, list[ContextString]]
RoadmapText = Annotated[str, StringConstraints(max_length=200, strip_whitespace=True)]


class ScoreBreakdown(BaseModel):
    """Component scores; keyword score is null when no JD skills were found."""

    keyword_match: int | None
    semantic_similarity: int | None
    structure_quality: int


class CandidateProfileResponse(BaseModel):
    """Optional candidate contact fields extracted from the resume."""

    name: str | None = None
    designation: str | None = None
    email: str | None = None
    email_confidence: Literal["high", "low"] | None = None
    phone: str | None = None
    address: str | None = None
    links: dict[str, str] = Field(default_factory=dict)


class Suggestion(BaseModel):
    """A concise, sourced resume improvement suggestion."""

    model_config = {"extra": "forbid"}

    priority: Literal["high", "medium", "low"]
    category: Literal["keywords", "sections", "structure", "experience", "formatting", "content"]
    text: str = Field(min_length=1, max_length=300)
    source: Literal["rule", "llm"]


class AnalyzeResponse(BaseModel):
    """Stable JSON shape returned by POST /api/analyze."""

    overall_score: int
    score_breakdown: ScoreBreakdown
    matched_keywords: list[str]
    missing_keywords: list[str]
    other_terms: list[str] = Field(default_factory=list)
    sections_found: list[str]
    sections_missing: list[str]
    warnings: list[str] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list, max_length=8)
    candidate_profile: CandidateProfileResponse
    experience_months_estimate: int | None
    languages_found: list[str]
    structure_breakdown: dict[str, int]
    skill_evidence: dict[str, list[str]] = Field(default_factory=dict, max_length=50)


class AgentContext(BaseModel):
    """Small PII-free summary sufficient for stateless career assistance."""

    model_config = ConfigDict(extra="forbid")

    overall_score: int = Field(ge=0, le=100)
    keyword_match: int | None = Field(default=None, ge=0, le=100)
    semantic_similarity: int | None = Field(default=None, ge=0, le=100)
    structure_quality: int | None = Field(default=None, ge=0, le=100)
    matched_keywords: list[ContextString] = Field(default_factory=list, max_length=50)
    missing_keywords: list[ContextString] = Field(default_factory=list, max_length=50)
    other_terms: list[ContextString] = Field(default_factory=list, max_length=15)
    sections_found: list[ContextString] = Field(default_factory=list, max_length=12)
    sections_missing: list[ContextString] = Field(default_factory=list, max_length=12)
    skill_evidence: ContextSkillEvidence = Field(default_factory=dict, max_length=50)
    experience_months_estimate: int | None = Field(default=None, ge=0)

    @field_validator("matched_keywords", "missing_keywords", "other_terms", "sections_found", "sections_missing")
    @classmethod
    def strip_context_strings(cls, values: list[str]) -> list[str]:
        """Strip user-supplied context labels and reject blank entries."""
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("Context strings must not be blank.")
        return cleaned

    @field_validator("skill_evidence")
    @classmethod
    def validate_skill_evidence(cls, value: ContextSkillEvidence) -> ContextSkillEvidence:
        """Require nonblank, bounded section labels in evidence mappings."""
        cleaned: ContextSkillEvidence = {}
        for skill, sections in value.items():
            name = skill.strip()
            labels = [section.strip() for section in sections]
            if not name or not labels or len(labels) > 12 or any(not section for section in labels):
                raise ValueError("Skill evidence entries must contain nonblank values.")
            cleaned[name] = labels
        return cleaned


class RoadmapPhase(BaseModel):
    """One bounded, actionable stage in a career roadmap."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=80)
    weeks_label: str = Field(min_length=1, max_length=40)
    skills: list[ContextString] = Field(default_factory=list, max_length=3)
    actions: list[RoadmapText] = Field(min_length=1, max_length=4)
    project_idea: str = Field(min_length=1, max_length=200)
    deliverables: list[RoadmapText] = Field(
        default_factory=lambda: ["Complete the phase learning steps and save a short record of the work."],
        min_length=1,
        max_length=4,
    )
    milestone: str = Field(
        default="Complete the listed deliverables and review the resulting evidence.",
        min_length=1,
        max_length=150,
    )

    @field_validator("title", "weeks_label", "project_idea", "milestone")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        """Strip whitespace from short roadmap labels and text."""
        value = value.strip()
        if not value:
            raise ValueError("Roadmap text must not be blank.")
        return value

    @field_validator("skills", "actions", "deliverables")
    @classmethod
    def strip_list_text(cls, values: list[str]) -> list[str]:
        """Strip whitespace from roadmap list entries."""
        cleaned = [value.strip() for value in values]
        if any(not value for value in cleaned):
            raise ValueError("Roadmap list entries must not be blank.")
        return cleaned


class CareerRoadmap(BaseModel):
    """Validated roadmap returned from a rule fallback or Gemini."""

    model_config = ConfigDict(extra="forbid")

    phases: list[RoadmapPhase] = Field(min_length=1, max_length=6)
    source: Literal["rule", "llm"]


class CareerRoadmapRequest(BaseModel):
    """Bounded JSON request for a stateless career roadmap."""

    model_config = ConfigDict(extra="forbid")

    context: AgentContext
    goal: str | None = Field(default=None, max_length=100)
    weeks: int = Field(default=8, ge=2, le=26)

    @field_validator("goal")
    @classmethod
    def strip_goal(cls, value: str | None) -> str | None:
        """Trim optional roadmap goal text and normalize blank goals to None."""
        return value.strip() or None if value is not None else None


class CareerRoadmapPdfRequest(BaseModel):
    """Bounded request body for rendering an existing roadmap as a PDF."""

    model_config = ConfigDict(extra="forbid")

    roadmap: CareerRoadmap
    goal: str | None = Field(default=None, max_length=100)

    @field_validator("goal")
    @classmethod
    def strip_goal(cls, value: str | None) -> str | None:
        """Trim optional target text."""
        return value.strip() or None if value is not None else None


class AgentHistoryMessage(BaseModel):
    """One untrusted, bounded prior chat turn."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        """Reject empty-after-trim history content."""
        value = value.strip()
        if not value:
            raise ValueError("History content must not be blank.")
        return value


class CareerChatRequest(BaseModel):
    """Bounded JSON request for one stateless career chat turn."""

    model_config = ConfigDict(extra="forbid")

    context: AgentContext
    message: str = Field(min_length=1, max_length=500)
    history: list[AgentHistoryMessage] = Field(default_factory=list, max_length=8)
    roadmap: CareerRoadmap | None = None

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        """Reject blank chat messages after trimming."""
        value = value.strip()
        if not value:
            raise ValueError("Message must not be blank.")
        return value


class CareerChatResponse(BaseModel):
    """Single bounded chat answer with its deterministic or LLM source."""

    answer: str = Field(min_length=1, max_length=2000)
    source: Literal["rule", "llm"]


class OrganizationScreenResponse(BaseModel):
    """Compact screening result without resume text or unnecessary profile data."""

    candidate_name: str | None
    overall_score: int
    keyword_match: int | None
    semantic_similarity: int | None
    structure_quality: int
    matched_keywords: list[str]
    missing_keywords: list[str]
    experience_months_estimate: int | None
    warnings: list[str]


class OrganizationReportCandidate(BaseModel):
    """Bounded score summary supplied for a recruiter report."""

    model_config = ConfigDict(extra="forbid")

    candidate_name: str | None = Field(default=None, max_length=100)
    overall_score: int = Field(ge=0, le=100)
    keyword_match: int | None = Field(default=None, ge=0, le=100)
    semantic_similarity: int | None = Field(default=None, ge=0, le=100)
    structure_quality: int = Field(ge=0, le=100)
    matched_keywords: list[ContextString] = Field(default_factory=list, max_length=50)
    missing_keywords: list[ContextString] = Field(default_factory=list, max_length=50)
    experience_months_estimate: int | None = Field(default=None, ge=0)
    warnings: list[ContextString] = Field(default_factory=list, max_length=20)
    selected: bool
    rank: int = Field(ge=1, le=100)


class OrganizationReportRequest(BaseModel):
    """Validated, bounded report data; contains summaries rather than resumes."""

    model_config = ConfigDict(extra="forbid")

    job_title: str = Field(min_length=1, max_length=100)
    shortlist_size: int = Field(ge=1, le=100)
    total_uploaded: int = Field(ge=0, le=100)
    total_processed: int = Field(ge=0, le=100)
    candidates: list[OrganizationReportCandidate] = Field(max_length=100)

    @field_validator("job_title")
    @classmethod
    def clean_job_title(cls, value: str) -> str:
        """Trim and reject blank job titles."""
        value = value.strip()
        if not value:
            raise ValueError("Job title must not be blank.")
        return value

    @field_validator("total_processed")
    @classmethod
    def processed_not_above_uploaded(cls, value: int, info) -> int:
        """Reject impossible processing totals."""
        uploaded = info.data.get("total_uploaded", value)
        if value > uploaded:
            raise ValueError("Processed count cannot exceed uploaded count.")
        return value


class BuilderQuestion(BaseModel):
    """One deterministic missing-information prompt and optional user answer."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=80)
    question: str = Field(min_length=1, max_length=240)
    answer: str | None = Field(default=None, max_length=1000)


class BuilderDraft(BaseModel):
    """Editable, bounded resume facts and checklist answers held by the client."""

    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, max_length=100)
    designation: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=250)
    links: dict[str, str] = Field(default_factory=dict, max_length=10)
    summary: str = Field(default="", max_length=3000)
    skills: list[ContextString] = Field(default_factory=list, max_length=50)
    education: list[RoadmapText] = Field(default_factory=list, max_length=30)
    experience: list[RoadmapText] = Field(default_factory=list, max_length=40)
    projects: list[RoadmapText] = Field(default_factory=list, max_length=30)
    missing: list[BuilderQuestion] = Field(default_factory=list, max_length=60)


class ResumeExperience(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(default="", max_length=120)
    company: str = Field(default="", max_length=120)
    dates: str = Field(default="", max_length=80)
    bullets: list[RoadmapText] = Field(default_factory=list, max_length=12)


class ResumeProject(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    tech: list[ContextString] = Field(default_factory=list, max_length=30)
    bullets: list[RoadmapText] = Field(default_factory=list, max_length=12)


class ResumeDoc(BaseModel):
    """Editable structured resume content, with bounded text and list sizes."""

    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, max_length=100)
    designation: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=250)
    links: dict[str, str] = Field(default_factory=dict, max_length=10)
    summary: str = Field(default="", max_length=3000)
    skills: list[ContextString] = Field(default_factory=list, max_length=50)
    experience: list[ResumeExperience] = Field(default_factory=list, max_length=40)
    projects: list[ResumeProject] = Field(default_factory=list, max_length=30)
    education: list[RoadmapText] = Field(default_factory=list, max_length=30)


class BuilderGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    draft: BuilderDraft
    job_description: str = Field(min_length=100, max_length=10_000)
    target_title: str | None = Field(default=None, max_length=100)


class BuilderGenerateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resume: ResumeDoc
    source: Literal["rule", "llm"]


class BuilderPdfRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resume: ResumeDoc
    template: Literal["modern", "minimal", "contemporary"] = "modern"
