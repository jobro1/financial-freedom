from fastapi import FastAPI
from pydantic import BaseModel
import LLM

app = FastAPI()


class ChatRequest(BaseModel):
    chat_id: str
    message: str


@app.get("/ping")
async def ping():
    return {
        "chat_id": "550e8400-e29b-41d4-a716-446655440000",
        "message": "a test message"
    }


@app.post("/chat")
async def chat(request: ChatRequest):
    result = LLM.chat_with_ollama(request.chat_id, request.message)
    return result