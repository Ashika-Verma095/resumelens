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
