# Lithuania 112 Events

Frontend: Vite as the build tool and React as the framework.
Backend: FastAPI app in `tele/`.

## How to run

### 1. Backend (FastAPI)

```bash
# activate the Python virtual environment
# Windows (PowerShell):
tele\myenv\Scripts\Activate.ps1
# Windows (Git Bash):  source tele/myenv/Scripts/activate
# macOS/Linux:         source tele/myenv/bin/activate

cd tele
uvicorn server:app --reload
```

The API now runs at http://127.0.0.1:8000.

### 2. Frontend (React + Vite)

In a second terminal, from the project root:

```bash
cp .env.example .env     # then open .env and put your Google Maps key in it
npm install
npm run dev
```

Open the address Vite prints (usually http://localhost:5173).

`.env` settings:

- `VITE_GOOGLE_MAPS_API_KEY` - your Google Maps API key (keep it secret, don't commit `.env`)
- `VITE_API_URL` - backend address, defaults to `http://127.0.0.1:8000`

## Folder structure

```
lt112-web/
├── node_modules/      ← downloaded libraries (ignore, never touch)
├── public/            ← static files (favicon, etc.)
├── src/               ← YOUR code goes here
│   ├── App.jsx        ← the main component, what we'll edit
│   ├── api.js         ← backend address + small fetch helper
│   ├── App.css
│   ├── index.css
│   ├── main.jsx       ← entry point that loads App.jsx
│   └── assets/
├── tele/              ← FastAPI backend (server.py)
├── index.html         ← root HTML, rarely touched
├── package.json       ← project config and dependencies
└── vite.config.js     ← Vite settings
```
