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

## Pages and themes

The app is a client-side single-page application with routes `/`, `/analyze`, `/how-it-works`, `/features`, and `/about`. Vercel's `vercel.json` rewrite sends direct route visits to the app entry point. The shared header and footer appear on every route, with browser history handled by React Router.

The theme control switches between a warm ivory and forest-green light theme and the existing navy and cyan dark theme. With no saved choice, the system preference is used. An explicit choice is saved in `localStorage` so it persists across refreshes.

## Tests and production build

```powershell
npm test
npm run build
npm run preview
```

Tests use Vitest and Testing Library and do not call the backend or Gemini.

The UI uses Tailwind CSS 4.3.5 through the official `@tailwindcss/vite` plugin.
