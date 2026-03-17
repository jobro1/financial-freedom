from flask import Flask, render_template, request

app = Flask(__name__)

chat_history = []

@app.route("/", methods=["GET","POST"])
def chat():
    question = ""
    answer = ""

    # als gebruiker een vraag stuurt
    if request.method == "POST":
        question = request.form["question"]
        answer = "Dit is een voorbeeld antwoord."

        chat_history.append({
            "question": question,
            "answer": answer,
            "sources": ["Bron 1", "Bron 2"]
        })
        # Retrieval step voorbeeld
        # retrieved_info = search_database(question) # Returnt bijvoorbeeld een directory of JSON [{'text': ..., 'source':...}]

        # Vervolgens geeft RAG de vraag en context mee aan de LLM
        # context = "\n".join([info['text'] for info in retrieved_info]) # alle retrieved text joinen en mooi formatten
        # answer = call_llm(question, context) # Hier waarschijnlijk OLLama toevoegen

        # Bronnen verzamelen, ook nog meegeven aan de template uiteindelijk
        # sources = [info['source'] for info in retrieved_info]

    return render_template(
        "UI_opzet.html",
        chat_history=chat_history,
    )

app.run(debug=True)