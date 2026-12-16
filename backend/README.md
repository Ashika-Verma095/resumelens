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
