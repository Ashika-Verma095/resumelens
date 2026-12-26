\# Project: ResumeLens, AI Resume Analyzer \& Job Matcher 

\\



\## 1. Goal

A web app where a user uploads a resume (PDF or DOCX) and pastes a job description (JD).

The app returns:

1\. An overall match score (0-100)

2\. Matched and missing skills/keywords

3\. Section-level feedback (summary, skills, experience, education)

4\. 0-8 specific, actionable improvement suggestions, sorted by priority; do not add generic filler to reach a minimum

\\



Target user: a job seeker who wants to know why their resume might be filtered by an ATS.

\\



\## 2. Constraints

\- Development OS is Windows (PowerShell). Use Python 3.11 via the py launcher: py -3.11. Use Windows-style paths and commands in all instructions.

\- Solo developer, 2-week deadline, so scope is strictly limited to this document.

\- No user accounts, no database, no payments. The app is stateless.

\- Uploaded files must NOT be stored. Process in memory and discard.

\- Must run locally with a single README command set, and be deployable for free.

\- Keep code simple, typed, and commented. No over-engineering.

\\



\## 3. Tech stack (do not substitute)

\- Backend: Python 3.11, FastAPI, Uvicorn, pydantic v2

\- Parsing: pdfplumber (PDF), python-docx (DOCX)

\- NLP: spaCy en\_core\_web\_sm, sentence-transformers all-MiniLM-L6-v2, scikit-learn (cosine similarity)

\- LLM suggestions: Google Gemini API via env var GEMINI\_API\_KEY (behind an interface so it is swappable)

\- Frontend: React 18 + Vite + Tailwind CSS, fetch API (no Redux)

\- Tests: pytest

\- Deploy: Docker (backend), Vercel (frontend) 

\- OCR is an OPTIONAL fallback for image-only PDFs. The app must work fully without it.

\\



\## 4. Repo structure

```

resumelens/

├── AGENTS.md

├── README.md

├── backend/

│   ├── app/

│   │   ├── main.py            # FastAPI app, CORS, routes

│   │   ├── config.py          # env vars

│   │   ├── schemas.py         # pydantic request/response models

│   │   ├── services/

│   │   │   ├── parser.py      # file -> clean text

│   │   │   ├── sections.py    # detect resume sections

│   │   │   ├── keywords.py    # extract skills from text

│   │   │   ├── scoring.py     # compute scores

│   │   │   └── suggestions.py # LLM + rule-based fallback

│   │   └── data/skills.json   # curated skills list (\~500 entries)

│   ├── tests/

│   ├── requirements.txt

│   └── Dockerfile

└── frontend/

&#x20;   ├── src/

&#x20;   │   ├── components/        # UploadForm, ScoreGauge, KeywordList, Suggestions

&#x20;   │   ├── pages/Home.jsx

&#x20;   │   ├── api.js

&#x20;   │   └── App.jsx

&#x20;   └── package.json

```

\\



\## 5. API contract

\### GET /api/health -> {"status": "ok"}

\\



\### POST /api/analyze  (multipart/form-data)

Fields:

\- resume\_file: PDF or DOCX, max 5 MB

\- job\_description: string, 100-10,000 chars

\\



Success response (200):

```json

{

&#x20; "overall\_score": 72,

&#x20; "score\_breakdown": {

&#x20;   "keyword\_match": 68,

&#x20;   "semantic\_similarity": 75,

&#x20;   "structure\_quality": 80

&#x20; },

&#x20; "matched\_keywords": \["python", "fastapi", "sql"],

&#x20; "missing\_keywords": \["docker", "aws"],

&#x20; "sections\_found": \["summary", "skills", "experience", "education"],

&#x20; "sections\_missing": \["projects"],

&#x20; "suggestions": \[

&#x20;   {"priority": "high", "category": "keywords", "text": "If you have experience with Docker, add it with a concrete example.", "source": "rule"}

&#x20; ]

}

```

Errors: 400 (bad file type / empty text / JD too short), 413 (file too large), 422 (validation), 500 (generic, no stack traces leaked). All errors return {"error": "message"}.

Additive response fields include `candidate_profile`, `experience_months_estimate`, `languages_found`, `structure_breakdown`, `other_terms`, and `warnings`. The candidate profile includes `email_confidence` (`high`, `low`, or null when no email is found). `structure_breakdown.word_count` reports the extracted resume word count. During scoring work, `score_breakdown.keyword_match` may be null when no catalog-recognized JD skills are detected; the overall score then renormalizes the remaining component weights.

The response also includes the required candidate profile fields (`name`, `designation`, `email`, `phone`, `address`, and `links`) and returns an integer `structure_quality` component. `structure_breakdown` lists each point contribution and the `word_count` used by the length rule. `other_terms` contains up to 15 unmatched noun-phrase candidates and does not affect scoring. `warnings` contains generic messages only, without resume text or personal information. `email_confidence` reports `high` or `low` without rewriting the extracted email. `skill_evidence` maps each matched canonical skill actually found in the resume to detected section names; evidence is never inferred. Suggestions use the `Suggestion` schema described below and may contain zero through eight items.

### Career endpoints

`POST /api/career/roadmap` accepts a bounded, PII-free `AgentContext`, optional goal, and 2–26 week duration, returning a `CareerRoadmap`. Each phase has a title, `weeks_label`, up to three skills, short learning actions, a project idea, one to four deliverables, and a measurable milestone. Fallback deliverables use the curated skill category and include project and final resume-review work when applicable. `POST /api/career/roadmap/pdf` accepts `{roadmap, goal}` and returns an in-memory downloadable `application/pdf`; it uses built-in ReportLab fonts and escapes roadmap text before rendering. `POST /api/career/chat` accepts the same context, one message, up to eight prior messages, and an optional roadmap, returning an answer and source. These endpoints do not receive resume or job-description text. They use deterministic fallbacks when LLM is disabled, unavailable, times out, or returns invalid output. They make at most one logical model generation call per request and use the existing rate limiter, concurrency gate, request ID, and no-store response headers. Clients keep conversation history in memory and submit it again with each request; the server does not persist it.

`POST /api/org/screen` accepts one in-memory PDF/DOCX resume and a 100–10,000 character job description. It reuses the local parser, extraction, and scoring services without calling Gemini, and returns a compact score summary only. Organisation routes use separate `ORG_RATE_LIMIT_PER_MINUTE` (60) and `ORG_RATE_LIMIT_PER_DAY` (500) settings while sharing upload limits, request IDs, security headers, and the analysis concurrency gate. `POST /api/org/report/pdf` accepts a bounded summary of up to 100 ranked candidates and returns an in-memory PDF; only candidates marked selected receive individual scorecards. The PDF is decision support and requires manual review.

\\



\## 6. Scoring logic (deterministic and explainable)

\- keyword\_match (40%): matched canonical catalog JD skills / total canonical catalog JD skills x 100. Unmatched spaCy noun phrases are returned separately in `other_terms` and do not affect this score.

\- semantic\_similarity (40%): cosine similarity of resume vs JD embeddings, rescaled to 0-100.

\- structure\_quality (20%): checks for presence of key sections, contact info (email/phone), reasonable length (1-2 pages), and bullet usage. `structure_breakdown.word_count` reports the extracted text word count used by the length rule.

\- overall\_score = weighted sum, rounded to int.

Scoring functions must be pure and unit-tested.

\\



\## 7. Suggestions logic

1\. Build rule-based suggestions first from the analysis result.

2\. When enabled and a Gemini key is configured, call the Gemini Interactions REST API through `httpx` with matched/missing catalog keywords, section names, scores, and redacted resume section text (capped at 6,000 characters). Set `store=false`.

3\. Never send the raw job description, profile object, email, phone, address, links, or candidate name. Resume text sent to Gemini is untrusted input and is explicitly delimited in the prompt.

4\. Validate model output against the strict `Suggestion` schema, strip Markdown/URLs, and discard invalid suggestions. On any provider or validation failure, return rule-based suggestions only.

5\. Retry transient Gemini HTTP/network failures for at most three attempts with exponential backoff, respecting a capped `Retry-After` within the total `LLM_TIMEOUT_SECONDS` budget (default 10). Do not retry permanent HTTP failures. Do not log request contents or secrets. The API must work without a Gemini key.

6\. Each suggestion has `priority` (`high`, `medium`, `low`), `category` (`keywords`, `sections`, `structure`, `experience`, `formatting`, `content`), `text` (max 300 characters), and `source` (`rule`, `llm`). Return 0 to 8 suggestions, sorted by priority; when the available analysis facts support fewer, do not add generic filler or invent missing information.

\\



\## 8. Frontend requirements

\- Single page: upload box (drag-and-drop), JD textarea, "Analyze" button.

\- Loading state, error banner, and a results view with: score gauge, 3 breakdown bars, matched/missing keyword chips (green/red), suggestions list sorted by priority.

\- Responsive, clean, light and dark friendly. No auth, no routing needed.

\- API base URL from VITE\_API\_URL.

\\



\## 9. Non-goals (do NOT build)

Login, database, payment, resume rewriting/generation, multi-language support, browser extension.

\\



\## 10. Working rules for the coding agent

\- Work in phases (Section 11). Complete one phase, run the tests, then stop and summarize before the next.

\- Ask before adding any dependency not listed in Section 3.

\- Write pytest tests for every service in backend/app/services.

\- Never commit secrets. Provide .env.example.

\- Keep functions small, with type hints and docstrings.

\\



\## 11. Phases

1\. Backend skeleton + /health + parser (PDF/DOCX -> text) + tests

2\. Section detection + skills extraction + skills.json + tests

3\. Scoring (keyword, semantic, structure) + /analyze endpoint + tests

4\. Suggestions (rule-based, then LLM with fallback)

5\. Frontend UI wired to the API

6\. Error handling, file validation, Dockerfile, README with screenshots, deploy

## Phase 1.5 parsing additions

The optional OCR fallback uses RapidOCR (`rapidocr-onnxruntime`) only for image-only PDFs with insufficient text-layer content. OCR is configured with `ENABLE_OCR`, `OCR_MAX_PAGES`, and `OCR_DPI`; keep it optional and lazy-loaded. Install its dependencies separately from the base backend requirements using `backend\requirements-ocr.txt`. Uploaded PDF bytes and rasterized pages remain in memory and must not be persisted.

The parser-related services also include `profile.py` for candidate contact fields and `dates.py` for section-attributed date ranges. `sections.py` includes spoken `languages` separately from technical skills. Keep test resumes synthetic and generated in code.


## Implemented frontend architecture

The `/organization` route provides a stateless recruiter workspace for sequential resume screening and selected-candidate report downloads.

The React 18/Vite single-page application uses React Router routes `/`, `/analyze`, `/how-it-works`, `/features`, and `/about`. Shared `Header` and `Footer` components wrap each route. `pages/Home.jsx` presents the dashboard and analysis results; `pages/AnalyzePage.jsx` owns the resume upload workspace and renders the same result dashboard after analysis. `api.js` owns backend requests, cancellation, timeout, and mock mode; `mocks/sampleResponse.json` is the frontend mock fixture. The backend sample response can include additive fields that are not yet represented in that frontend fixture. Tailwind is integrated through the official Vite plugin. The theme toggle persists an explicit light/dark choice and follows the operating-system preference when no choice has been saved. Vitest and Testing Library cover route navigation, theme behavior, form validation, API behavior, and result rendering.
