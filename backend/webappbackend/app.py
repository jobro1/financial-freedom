from flask import Flask, render_template, request, jsonify
import requests
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "..", "..", "frontend", "pages"),
    static_folder=os.path.join(BASE_DIR, "..", "..", "frontend", "styles")
)

chat_history = []
current_chat_id = "null"
API_URL = "http://127.0.0.1:8000/chat"


@app.route("/", methods=["GET"])
def index():
    return render_template("UI_opzet.html", chat_history=chat_history)


@app.route("/ask", methods=["POST"])
def ask():
    global current_chat_id

    data = request.get_json()
    question = data.get("question", "").strip()

    if not question:
        return jsonify({
            "question": "",
            "answer": "No question provided.",
            "sources": []
        }), 400

    try:
        response = requests.post(
            API_URL,
            json={
                "chat_id": current_chat_id,
                "message": question
            },
            timeout=120
        )
        response.raise_for_status()
        result = response.json()

        current_chat_id = result.get("chat_id", current_chat_id)
        answer = result.get("response", "No response received.")
        sources = result.get("sources", [])

    except requests.RequestException as e:
        answer = f"Error while connecting to backend: {str(e)}"
        sources = []

    chat_item = {
        "question": question,
        "answer": answer,
        "sources": sources
    }

    chat_history.append(chat_item)

    return jsonify(chat_item)


if __name__ == "__main__":
    app.run(debug=True)