# Lithuania 112 Events - frontend

Frontend: Vite as the build tool and React as the framework.
The data comes from the FastAPI backend in `../backend` (start it first, see the backend README).

## How to run

From this `frontend/` folder:

```bash
cp .env.example .env     # Windows PowerShell: Copy-Item .env.example .env
                         # then open .env and put your Google Maps key in it
npm install
npm run dev
```

Open the address Vite prints (usually http://localhost:5173).

Other commands:

- `npm run build` - make a production build in `dist/`
- `npm run lint` - check the code with ESLint

## `.env` settings

- `VITE_GOOGLE_MAPS_API_KEY` - your Google Maps API key, needed for the Map page
  (keep it secret, never commit `.env`; it is already in `.gitignore`)
- `VITE_API_URL` - backend address, defaults to `http://127.0.0.1:8000` if not set

After changing `.env`, stop and restart `npm run dev` so Vite picks up the new values.

## Pages

- **Stats** - number of calls (or unique incidents) per category
- **Analytics** - four charts: per month, by category, category share, year over year
- **Forecast** - expected number of unique incidents in the next months, for all of Lithuania
- **Compare** - two cities side by side
- **Map** - pins, heatmap or danger zones, optional traffic layer, click a point for
  nearby history and a model prediction, and "Forecast for this area" for the visible map

The filter bar (event type, year, count) applies to the pages that use it.
"Count: Unique incidents" merges duplicate calls about the same incident.

## Folder structure

```
frontend/
├── node_modules/      ← downloaded libraries (ignore, never touch)
├── public/            ← static files (favicon, etc.)
├── src/
│   ├── App.jsx        ← the pages, filters and map
│   ├── api.js         ← backend address + small fetch helper (apiGet)
│   ├── Forecast.jsx   ← monthly forecast chart
│   ├── App.css
│   ├── index.css
│   ├── main.jsx       ← entry point that loads App.jsx
│   └── assets/
├── .env.example       ← copy to .env and fill in
├── index.html         ← root HTML, rarely touched
├── package.json       ← project config and dependencies
└── vite.config.js     ← Vite settings
```
