from flask import Flask, render_template, request

app = Flask(__name__)

@app.route("/", methods=["GET","POST"])
def chat():
    question = ""
    answer = ""

    # als gebruiker een vraag stuurt
    if request.method == "POST":
        question = request.form["question"]
        answer = "Dit is een voorbeeld antwoord."

    return render_template(
        "UI_opzet.html",
        question=question,
        answer=answer
    )

app.run(debug=True)