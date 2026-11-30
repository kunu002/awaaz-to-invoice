# AwaazSheet

A voice-first invoice workspace with a React frontend and a FastAPI backend. It supports English and Hinglish voice commands, invoice row editing, payment status, and CSV export. SQLite and deterministic parsing work locally without an API key; Gemini parsing is optional.

## Demo

- [Live app demo video](awaazsheet-demo.mov) (under one minute)
- [Visual walkthrough](demo-walkthrough.gif)

## Run locally

Use two terminals from the project directory.

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

The API health check is at <http://localhost:8000/api/health>.

### React frontend

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal, usually <http://localhost:5173>. The frontend uses `http://localhost:8000` by default. To point it at another backend, create `frontend/.env.local` with:

```env
VITE_API_URL=https://your-backend.example.com
```

## Voice input

Use a browser with Web Speech API support and allow microphone access. Tap the microphone to start or stop listening. You can also type commands, for example: `Add 12 notebooks at 45 rupees each for Sharma Sir, paid via UPI`.

## Optional Gemini parsing

Set `GEMINI_API_KEY` in `backend/.env`. The parser falls back to its built-in English/Hinglish parser if Gemini is unavailable.

## API

- `GET /api/rows` — list invoice rows and totals
- `POST /api/voice/parse` — parse and apply a voice/text command
- `POST /api/rows/manual` — add an invoice row
- `PATCH /api/rows/{id}` — edit a row
- `DELETE /api/rows/{id}` — remove a row
- `GET /api/export/csv` — download the ledger

## Lovable integration helper

`frontend-integration/api.ts` contains a standalone API client for integrating the backend with another frontend.
