"""Conservative skill matching and unknown noun-phrase candidates."""

from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any

import spacy
from spacy.language import Language


SKILLS_PATH = Path(__file__).resolve().parents[1] / "data" / "skills.json"
GENERIC_CANDIDATE_WORDS = {
    "team", "company", "experience", "candidate", "resume", "job", "role",
    "work", "skill", "skills", "responsibility", "responsibilities", "business",
}


@lru_cache(maxsize=1)
def _load_skill_data() -> dict[str, dict[str, Any]]:
    """Load the hand-maintained skills catalog once per process."""
    with SKILLS_PATH.open("r", encoding="utf-8") as skills_file:
        data: dict[str, dict[str, Any]] = json.load(skills_file)
    return data


@lru_cache(maxsize=1)
def _load_alias_lookup() -> dict[str, str]:
    """Build a case-folded alias-to-canonical-name lookup once."""
    lookup: dict[str, str] = {}
    for canonical, details in _load_skill_data().items():
        for name in [canonical, *details.get("aliases", [])]:
            normalized = name.casefold().strip()
            existing = lookup.get(normalized)
            if existing is not None and existing != canonical:
                raise ValueError(f"Skill alias {name!r} maps to multiple canonical skills.")
            lookup[normalized] = canonical
    return lookup


@lru_cache(maxsize=1)
def _get_skill_patterns() -> tuple[tuple[str, re.Pattern[str], str], ...]:
    """Compile exact, boundary-aware patterns for every canonical name and alias."""
    lookup = _load_alias_lookup()
    patterns: list[tuple[str, re.Pattern[str], str]] = []
    for alias, canonical in lookup.items():
        left_boundary = r"(?<!\w)"
        right_boundary = r"(?!\w)"
        if canonical == "c":
            # Do not let C match the prefix of C++ or C#.
            right_boundary = r"(?![\w+#])"
        patterns.append(
            (canonical, re.compile(left_boundary + re.escape(alias) + right_boundary, re.IGNORECASE), alias)
        )
    return tuple(patterns)


def extract_skills(text: str) -> list[str]:
    """Find known skills using case-insensitive whole-term matching.

    The short names C, R, and Go require programming-language context. C is
    also guarded against matching the prefixes of C++ and C#.
    """
    matches: list[tuple[int, int, str]] = []
    for canonical, pattern, _alias in _get_skill_patterns():
        for match in pattern.finditer(text):
            if _is_ambiguous_short_skill(canonical, match, text):
                continue
            matches.append((match.start(), match.end(), canonical))

    matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    found: list[str] = []
    seen: set[str] = set()
    accepted_spans: list[tuple[int, int]] = []
    for _start, _end, canonical in matches:
        if any(_start < end and _end > start for start, end in accepted_spans):
            continue
        accepted_spans.append((_start, _end))
        if canonical not in seen:
            seen.add(canonical)
            found.append(canonical)
    return found


def _is_ambiguous_short_skill(canonical: str, match: re.Match[str], text: str) -> bool:
    """Require nearby language or programming cues for very short skill names."""
    if canonical not in {"c", "r", "go"}:
        return False
    context = text[max(0, match.start() - 35): min(len(text), match.end() + 35)]
    if canonical == "c":
        return not re.search(
            r"\b(?:c\s+(?:language|programming|developer|code)|(?:programming|written|coded)\s+in\s+c)\b",
            context,
            re.IGNORECASE,
        )
    if canonical == "r":
        return not re.search(
            r"\b(?:r\s+(?:language|programming|developer|studio)|(?:using|with|in|proficient in|experience with)\s+r)\b|\b(?:rstudio|tidyverse|ggplot2)\b",
            context,
            re.IGNORECASE,
        )
    return not re.search(
        r"\b(?:go\s+(?:lang|language|programming|developer|development|backend|engineer)|(?:using|with|in|proficient in|experience with)\s+go|golang)\b",
        context,
        re.IGNORECASE,
    )


@lru_cache(maxsize=1)
def _load_nlp() -> Language:
    """Load the configured small English spaCy model once per process."""
    return spacy.load("en_core_web_sm")


def extract_skill_candidates(text: str) -> list[str]:
    """Return up to 15 conservative, unknown noun-phrase skill candidates."""
    nlp = _load_nlp()
    aliases = _load_alias_lookup()
    candidates: list[str] = []
    seen: set[str] = set()

    for chunk in nlp(text).noun_chunks:
        tokens = [token for token in chunk if not token.is_punct and not token.is_space]
        words = [token for token in tokens if token.is_alpha or token.like_num]
        if not words or len(words) > 3:
            continue
        if any(token.pos_ == "PRON" or token.lemma_.casefold() in GENERIC_CANDIDATE_WORDS for token in tokens):
            continue
        if all(token.is_stop for token in words):
            continue

        candidate = " ".join(chunk.text.casefold().split())
        if candidate in aliases or extract_skills(candidate):
            continue
        if candidate in seen or set(candidate.split()) & GENERIC_CANDIDATE_WORDS:
            continue
        candidates.append(candidate)
        seen.add(candidate)
        if len(candidates) == 15:
            break
    return candidates


def compare_skills(resume_text: str, jd_text: str) -> dict[str, list[str]]:
    """Compare recognized resume and JD skills, and surface unknown JD phrases."""
    resume_skills = extract_skills(resume_text)
    jd_skills = extract_skills(jd_text)
    resume_set = set(resume_skills)
    jd_set = set(jd_skills)
    return {
        "jd_skills": jd_skills,
        "resume_skills": resume_skills,
        "matched": [skill for skill in jd_skills if skill in resume_set],
        "missing": [skill for skill in jd_skills if skill not in resume_set],
        "extra_jd_candidates": extract_skill_candidates(jd_text),
    }
