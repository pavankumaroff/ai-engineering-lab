# AI Engineering Lab

A hands-on project for learning how to build AI applications. The first experiment is a Gemini chat app with a React frontend, a FastAPI backend, and PostgreSQL for conversation history.

Replies stream into the chat using Server-Sent Events (SSE). You can stop a reply midstream or start a new chat. The browser keeps the active conversation ID in local storage so it can reload the messages after a refresh.

## Run locally

You'll need Python (this project uses 3.14 locally), Node.js 22.12 or later, npm, PostgreSQL, and a Gemini API key. The commands below use PowerShell and start from the repository root.

### 1. Configure the backend

Create an empty PostgreSQL database named `ai_learning` using your preferred database client. Then set up the Python environment.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.sample .env }
```

Edit [the backend settings](backend/.env.sample) in your local `backend/.env` file.

| Variable | Value |
| --- | --- |
| `GEMINI_API_KEY` | Your Gemini API key. Keep it on the backend. |
| `GEMINI_MODEL` | A Gemini model available to your API key. |
| `DATABASE_URL` | Replace the sample username and password with your PostgreSQL credentials. Keep the `postgresql+asyncpg://` prefix. |

### 2. Start the API

From `backend`, apply the database migrations and start FastAPI.

```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open the [interactive API docs](http://127.0.0.1:8000/docs) to check that the server is running.

### 3. Start the frontend

Open a second terminal at the repository root.

```powershell
cd frontend
if (!(Test-Path .env)) { Copy-Item .env.sample .env }
npm ci
npm run dev -- --port 5173 --strictPort
```

Open [http://localhost:5173](http://localhost:5173). FastAPI allows this exact browser origin. The [frontend sample](frontend/.env.sample) sets `VITE_API_BASE_URL` to `http://127.0.0.1:8000/api/v1`.

To check the full setup, send a message, wait for the reply to finish, then refresh the page. The conversation should reappear.

## API routes

All paths below start with `/api/v1/ai`.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/conversations` | Create a conversation. |
| POST | `/conversations/{conversation_id}/stream` | Send a message and stream the reply. |
| GET | `/conversations/{conversation_id}/messages` | Retrieve saved messages. |
| POST | `/chat/stream` | Stream a reply without a saved conversation. |
