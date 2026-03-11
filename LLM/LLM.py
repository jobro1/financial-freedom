import json
import uuid
import os
import ollama

LLM = "gemma3:1b"
chat_location = "./chats/"

def chat_with_ollama(chat_id, user_message):
    # 1. Setup directory and paths
    storage_dir = chat_location
    if not os.path.exists(storage_dir):
        os.makedirs(storage_dir)

    chat_history = []

    # 2. Determine if we are loading an old chat or starting a new one
    if chat_id and chat_id.lower() != "null":
        file_path = os.path.join(storage_dir, f"{chat_id}.json")
        if os.path.exists(file_path):
            with open(file_path, 'r') as f:
                chat_history = json.load(f)
    else:
        # Generate a new unique ID for a new chat
        chat_id = str(uuid.uuid4())

    # 3. Add the user's new message to history
    chat_history.append({'role': 'user', 'content': user_message})

    # 4. Call Ollama
    response = ollama.chat(model=LLM, messages=chat_history)
    assistant_message = response['message']['content']

    # 5. Append assistant response and save to JSON
    chat_history.append({'role': 'assistant', 'content': assistant_message})

    with open(os.path.join(storage_dir, f"{chat_id}.json"), 'w') as f:
        json.dump(chat_history, f, indent=4)

    # 6. Return the required JSON format
    return {
        "chat_id": chat_id,
        "response": assistant_message
    }