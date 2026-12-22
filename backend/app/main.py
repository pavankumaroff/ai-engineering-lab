import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.modules.ai.router import router as ai_router

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="AI Learning API")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(ai_router, prefix="/api/v1")
