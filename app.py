from flask import Flask, render_template, request

app = Flask(__name__)

@app.route("/", methods=["GET","POST"])
def chat():
    question = ""
    answer = ""
    # sources = []

    # als gebruiker een vraag stuurt
    if request.method == "POST":
        question = request.form["question"]
        answer = "Dit is een voorbeeld antwoord."

        # Retrieval step voorbeeld
        # retrieved_info = search_database(question) # Returnt bijvoorbeeld een directory of JSON [{'text': ..., 'source':...}]

        # Vervolgens geeft RAG de vraag en context mee aan de LLM
        # context = "\n".join([info['text'] for info in retrieved_info]) # alle retrieved text joinen en mooi formatten
        # answer = call_llm(question, context) # Hier waarschijnlijk OLLama toevoegen

        # Bronnen verzamelen, ook nog meegeven aan de template uiteindelijk
        # sources = [info['source'] for info in retrieved_info]

    return render_template(
        "UI_opzet.html",
        question=question,
        answer=answer
    )

app.run(debug=True)