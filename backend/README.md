# ResumeLens backend

## Run locally

From the repository root in PowerShell:

```powershell
& "C:\Users\ASHIKA VERMA\AppData\Local\Programs\Python\Python311\python.exe" -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
backend\.venv\Scripts\python.exe -m spacy download en_core_web_sm
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
backend\.venv\Scripts\python.exe -m pytest backend\tests
```

If you choose to activate the venv in PowerShell, run `backend\.venv\Scripts\Activate.ps1`. If PowerShell blocks script activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

The curated `backend/app/data/skills.json` catalog is intended for manual review and editing.
After installation, use the command above to download the English model required for conservative noun-phrase candidate extraction.

## Scoring model

The scoring service uses `sentence-transformers==6.3.0`, `scikit-learn==1.9.1` (a Sentence Transformers runtime dependency), and CPU-only `torch==2.11.0+cpu`. Install the CPU wheel from the PyTorch CPU index before the requirements file to avoid CUDA packages. The embedding service loads `sentence-transformers/all-MiniLM-L6-v2` lazily on the first real analysis request and downloads about 91 MB of model data then. Unit and endpoint tests use fake embeddings and do not download model data.

The local install commands should include the CPU wheel install before requirements:

```powershell
backend\.venv\Scripts\python.exe -m pip install torch==2.11.0+cpu --index-url https://download.pytorch.org/whl/cpu
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

Run the optional real-model integration test explicitly with:

```powershell
backend\.venv\Scripts\python.exe -m pytest -m slow
```

Resume texts are split at sentence or paragraph boundaries into chunks capped at 240 model tokens; vectors for each source text are averaged. This keeps long resumes from being silently truncated. Check resolved versions with `backend\.venv\Scripts\python.exe -m pip freeze`.

## Optional Gemini suggestions

Rule-based suggestions always run first. The API may return 0 to 8 specific suggestions sorted by priority; it does not add filler to reach a minimum. Gemini is optional; without `GEMINI_API_KEY`, or with `ENABLE_LLM=false`, the API returns rule-based suggestions and makes no network request. `httpx==0.28.1` is included in runtime requirements for the Gemini Interactions REST client. No Gemini SDK is used. Requests set `store=false` so Gemini does not retain the interaction for later retrieval.

When enabled with a key, selected resume section text is sent to Google's Gemini API. Before sending, the service redacts candidate name, email, phone, address, links, and contact-section text, and caps the total resume text at 6,000 characters. The raw job description and candidate profile object are not sent. Resume content is treated as untrusted data in a delimited prompt. Provider or validation failures fall back to rules.

Configuration in `backend\.env.example`:

| Variable | Default | Description |
| --- | --- | --- |
| `GEMINI_API_KEY` | empty | Optional Google AI Studio API key. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Configurable Gemini model identifier. Verify current free-tier availability, quotas, and model naming in [Google's model documentation](https://ai.google.dev/gemini-api/docs/models) and [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) before use. |
| `ENABLE_LLM` | `true` | Set false to use rule suggestions only. |
| `LLM_TIMEOUT_SECONDS` | `10` | Total request and retry time budget. |

The default `ALLOWED_ORIGINS` is limited to `http://localhost:5173` and `http://127.0.0.1:5173` for local Vite development.

The real API test is marked `live` and requires both `GEMINI_API_KEY` and `RUN_GEMINI_LIVE_TEST=1`; ordinary tests never call the network. In PowerShell, opt in explicitly:

```powershell
$env:RUN_GEMINI_LIVE_TEST = "1"
backend\.venv\Scripts\python.exe -m pytest -o addopts="" -m live
```

## Optional scanned-PDF OCR

The app first uses pdfplumber's text layer. If a PDF has fewer than 50 readable characters, it can use RapidOCR on up to three pages in memory. OCR is optional; without it, scanned PDFs return a clear `EmptyTextError`. The OCR package is loaded only on that fallback path.

Install the tested OCR package separately from the base requirements:

```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-ocr.txt
```

Configuration (environment variables):

| Variable | Default | Description |
| --- | --- | --- |
| `ENABLE_OCR` | `true` | Set to `false` to disable the OCR fallback. |
| `OCR_MAX_PAGES` | `3` | Maximum number of pages to OCR. |
| `OCR_DPI` | `200` | Requested render resolution; large pages are capped to about 2400 pixels on the longest edge. |

OCR results are approximate and may misread names, dates, or punctuation. Column ordering uses OCR line boxes and the same clear-gutter heuristic as text-layer PDFs; complex layouts can still be misordered. OCR cleanup joins only spaces around email punctuation and does not infer or rewrite words. Upload bytes and page images stay in memory and are discarded after parsing.

The tested install was `rapidocr-onnxruntime==1.4.4` on Python 3.11.9 / Windows x64, with `onnxruntime==1.32.0`; pip installed its runtime dependencies. First use may download OCR model data. A Linux deployment should install the same optional requirements in its container environment.

## API hardening limits

The limiter allows `RATE_LIMIT_PER_MINUTE` analyses per rolling minute (default 10) and `RATE_LIMIT_PER_DAY` per rolling day (default 100). It is **per process**, uses bounded in-memory state, and resets when the process restarts; it is not a shared limit across multiple workers or replicas. `TRUSTED_PROXY_COUNT` defaults to `0`, so the app uses the direct connection IP and ignores `X-Forwarded-For`. Set it only when a known proxy chain is in front of the app; the app then selects the client hop from the trusted suffix on the right. Incorrect proxy counts can permit spoofing or attribute clients to a proxy.

`MAX_CONCURRENT_ANALYSES` (default 2) rejects excess concurrent work with HTTP 503 and `Retry-After`. `ANALYZE_TIMEOUT_SECONDS` (default 60) bounds the response wait and returns HTTP 504. Python cannot forcibly stop a running worker thread: after a timeout, the worker keeps its slot until it actually finishes, preventing a timed-out request from freeing capacity while still consuming CPU or memory.

Requests are size-checked from `Content-Length` when available and while reading the in-memory body. `MAX_PDF_PAGES` (default 10), `MAX_DOCX_UNCOMPRESSED_MB` (default 50), and `MAX_DOCX_PARAGRAPHS` (default 10000) bound document parsing. Uploaded bytes are never written to permanent storage. The parser and multipart layer use memory-backed buffers; the test suite checks that the analyze path, including the OCR fallback branch, does not open files for writing.

`ENABLE_DOCS` defaults to `true` for local development and is set to `false` in the Docker image. The app rejects wildcard CORS origins and allows only configured origins, `GET`, `POST`, `OPTIONS`, and the `Content-Type` request header. Analyze responses include `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and a UUID `X-Request-ID`.

All environment variables, including the hardening settings, are listed in `backend\.env.example`. Numeric values are range-checked at startup; invalid settings fail fast without echoing the configured value.

### Hardening configuration reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `MAX_FILE_SIZE_MB` | `5` | Maximum uploaded file size. |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Exact comma-separated browser origins; wildcard origins are rejected. |
| `RATE_LIMIT_PER_MINUTE` | `10` | Per-IP rolling minute limit for `/api/analyze`. |
| `RATE_LIMIT_PER_DAY` | `100` | Per-IP rolling day limit for `/api/analyze`. |
| `TRUSTED_PROXY_COUNT` | `0` | Number of trusted proxies; zero ignores `X-Forwarded-For`. |
| `MAX_CONCURRENT_ANALYSES` | `2` | Simultaneous analyses before requests receive 503. |
| `ANALYZE_TIMEOUT_SECONDS` | `60` | Maximum time the request waits before returning 504. |
| `MAX_PDF_PAGES` | `10` | Maximum PDF pages parsed. |
| `MAX_DOCX_UNCOMPRESSED_MB` | `50` | Maximum sum of DOCX ZIP members before extraction. |
| `MAX_DOCX_PARAGRAPHS` | `10000` | Maximum DOCX body paragraphs parsed. |
| `ENABLE_DOCS` | `true` | Enables local OpenAPI docs; the container sets this to `false`. |
| `ENABLE_OCR` | `true` | Enables optional scanned-PDF OCR when installed. |
| `OCR_MAX_PAGES` | `3` | Maximum scanned pages sent through OCR. |
| `OCR_DPI` | `200` | OCR rendering resolution. |
| `ENABLE_LLM` | `true` | Enables optional Gemini suggestions when an API key is configured. |
| `LLM_TIMEOUT_SECONDS` | `10` | Gemini call and retry time budget. |
| `GEMINI_API_KEY` | empty | Optional secret; provide through the runtime environment only. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini model name. |

Configuration validation runs when `app.config` loads. Integer and timeout settings have bounded ranges; daily rate limit cannot be lower than the minute limit; empty or wildcard CORS configuration is rejected. Error messages name the invalid setting without printing its value.

## Local Docker image

From the repository root, build the default image (OCR stays optional):

```powershell
docker build -f backend\Dockerfile -t resumelens-backend:local .
docker run --rm -p 7860:7860 -e ALLOWED_ORIGINS=http://localhost:5173 resumelens-backend:local
```

The Dockerfile installs CPU-only `torch==2.11.0+cpu` first with `python -m pip install --no-cache-dir torch==2.11.0+cpu --index-url https://download.pytorch.org/whl/cpu`, then installs `backend\requirements.txt`. The pinned torch entry is satisfied by that first install, so pip does not select a CUDA wheel. It downloads the spaCy English model and `all-MiniLM-L6-v2` during image build, then sets `HF_HUB_OFFLINE=1` for runtime. `ENABLE_DOCS=false` is set in the image and `PORT` defaults to 7860.

To include optional OCR, build with `docker build --build-arg INSTALL_OCR=true -f backend\Dockerfile -t resumelens-backend:ocr .`; this adds the packages in `backend\requirements-ocr.txt` (RapidOCR and ONNX Runtime). The OCR-enabled image is larger; compare `docker images resumelens-backend` on the target platform to measure the exact difference.
