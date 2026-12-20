"""FastAPI application for the Medical Lab Assistant."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")  # reads GEMINI_API_KEY etc. Never sent to the browser.

from .agent import AgentError, LabAssistantAgent, get_api_key, get_model_name  # noqa: E402
from .prompts import DISCLAIMER  # noqa: E402

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("medical_lab_assistant")

FRONTEND_DIR = BASE_DIR / "frontend"
MAX_MESSAGE_CHARS = 2000
MAX_HISTORY_TURNS = 20
APP_VERSION = "1.0.0"

app = FastAPI(
    title="Medical Lab Assistant",
    description="Educational chatbot that explains medical laboratory tests. Not a diagnostic tool.",
    version=APP_VERSION,
)

_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


# ----------------------------------------------------------------- schemas
class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=MAX_MESSAGE_CHARS * 3)


class ChatRequest(BaseModel):
    message: str = Field(..., description="The user's question.")
    history: list[HistoryTurn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)

    @field_validator("message")
    @classmethod
    def _clean_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message must not be empty.")
        if len(value) > MAX_MESSAGE_CHARS:
            raise ValueError(f"Message is too long (maximum {MAX_MESSAGE_CHARS} characters).")
        return value


class Reference(BaseModel):
    title: str
    url: str
    source: str


class ChatResponse(BaseModel):
    reply: str
    references: list[Reference] = []
    disclaimer: str = DISCLAIMER
    model: str


# ---------------------------------------------------------------- handlers
@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    msg = str(first.get("msg", "Invalid request.")).removeprefix("Value error, ")
    loc = ".".join(str(p) for p in first.get("loc", []) if p != "body")
    detail = f"Invalid request: {msg}" + (f" ({loc})" if loc else "")
    return JSONResponse(status_code=422, content={"detail": detail})


@app.exception_handler(AgentError)
async def agent_error_handler(_: Request, exc: AgentError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(Exception)
async def unhandled_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error: %s", type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


# ------------------------------------------------------------------ routes
@app.get("/health", tags=["system"])
def health() -> dict:
    return {
        "status": "ok",
        "version": APP_VERSION,
        "gemini_api_key_configured": get_api_key() is not None,
        "model": get_model_name(),
    }


@app.post("/chat", response_model=ChatResponse, tags=["chat"])
def chat(request: ChatRequest) -> ChatResponse:
    # Sync endpoint: FastAPI runs it in a worker thread, so the blocking Gemini call
    # does not block the event loop.
    agent = LabAssistantAgent()
    result = agent.reply(request.message, [t.model_dump() for t in request.history])
    return ChatResponse(reply=result.reply, references=result.references, model=result.model)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
