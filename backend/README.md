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

Rule-based suggestions always run first. Gemini is optional; without `GEMINI_API_KEY`, or with `ENABLE_LLM=false`, the API returns rule-based suggestions and makes no network request. `httpx==0.28.1` is included in runtime requirements for the Gemini Interactions REST client. No Gemini SDK is used. Requests set `store=false` so Gemini does not retain the interaction for later retrieval.

When enabled with a key, selected resume section text is sent to Google's Gemini API. Before sending, the service redacts candidate name, email, phone, address, links, and contact-section text, and caps the total resume text at 6,000 characters. The raw job description and candidate profile object are not sent. Resume content is treated as untrusted data in a delimited prompt. Provider or validation failures fall back to rules.

Configuration in `backend\.env.example`:

| Variable | Default | Description |
| --- | --- | --- |
| `GEMINI_API_KEY` | empty | Optional Google AI Studio API key. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Configurable Gemini model identifier. Verify current free-tier availability, quotas, and model naming in [Google's model documentation](https://ai.google.dev/gemini-api/docs/models) and [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) before use. |
| `ENABLE_LLM` | `true` | Set false to use rule suggestions only. |
| `LLM_TIMEOUT_SECONDS` | `10` | Single-attempt request timeout. |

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
