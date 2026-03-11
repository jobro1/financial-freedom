from fastapi import FastAPI
import uuid

app = FastAPI()

@app.get("/ping")
async def ping():
    # Creating a static-style test response
    return {
        "chat_id": "550e8400-e29b-41d4-a716-446655440000",
        "message": "a test message"
    }

