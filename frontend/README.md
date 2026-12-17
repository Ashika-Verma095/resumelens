# ResumeLens frontend

## Installation

Use Node.js and npm, then install the pinned dependencies from this directory:

```powershell
npm install
```

## Running the frontend

Copy `.env.example` to `.env.local` when you need to change the API or mock setting. Start Vite with:

```powershell
npm run dev
```

Vite prints the local URL (normally `http://localhost:5173`).

## Running with the backend

Start the backend in another PowerShell window using the backend's Python 3.11 environment:

```powershell
cd ..\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Set `VITE_API_URL=http://localhost:8000` in `frontend\.env.local`. The backend's default CORS origins include localhost and 127.0.0.1 on port 5173.

## Mock mode

Set `VITE_USE_MOCK=true` to load the checked-in synthetic API sample after a short delay. No backend request is made. Set it to `false` to call the backend.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_URL` | `http://localhost:8000` | Backend base URL |
| `VITE_USE_MOCK` | `false` | Use the bundled sample response without a network call |

Vite reads these values at development-server startup and during build.

## Tests and production build

```powershell
npm test
npm run build
npm run preview
```

Tests use Vitest and Testing Library and do not call the backend or Gemini.

The UI uses Tailwind CSS 4.3.5 through the official `@tailwindcss/vite` plugin.
