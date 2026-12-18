# swfactory

Live, local software-factory control room for the January 11 demo.

The supplied ZIP is kept under `software-factory-control-room/` as a labeled offline reference/fallback. It is not used as the live event source.

## Start on Windows

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\pip install -r backend\requirements.txt
Start-Process powershell -ArgumentList '-NoExit','-Command','python -m uvicorn backend.app:app --reload --port 8000'
Set-Location frontend
npm install
npm run dev
```

Open http://localhost:5173. The live UI is driven by persisted FastAPI events. No browser timer or scripted mock event stream is used.

## Local mode

`DATABASE_URL` can point at PostgreSQL. If it is unset, the server uses a local SQLite file for development. Worker and approval boundaries are modeled in the API and persisted in the database; Docker/Git/Jira/PR/deploy adapters are explicit seams in `backend/factory.py`.

