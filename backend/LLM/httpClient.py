from fastapi import FastAPI
from pydantic import BaseModel
import LLM
import os
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

if BACKEND_DIR not in sys.path:
    sys.path.append(BACKEND_DIR)

from utils.logger import setup_logger

logger = setup_logger("mira.api")

app = FastAPI()


class ChatRequest(BaseModel):
    chat_id: str
    message: str


@app.get("/ping")
async def ping():
    logger.info("Ping endpoint called")
    return {
        "chat_id": "550e8400-e29b-41d4-a716-446655440000",
        "message": "a test message"
    }


@app.post("/chat")
async def chat(request: ChatRequest):
    logger.info(
        f"/chat called | chat_id={request.chat_id} | message={request.message}"
    )
    result = LLM.chat_with_ollama(request.chat_id, request.message)
    logger.info(
        f"/chat finished | chat_id={result.get('chat_id')} | sources_count={len(result.get('sources', []))}"
    )
    return result