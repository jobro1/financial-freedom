import json
import uuid
import os
import sys
import ollama

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

if BACKEND_DIR not in sys.path:
    sys.path.append(BACKEND_DIR)

from RAG_workflow.hybrid_search_engine import hybrid_search

LLM = "gemma3:1b"
chat_location = "./chats/"


# 🔥 HYBRID CONTEXT (signals + korte content)
def build_context_block(search_results):
    if not search_results:
        return "No context available."

    context_parts = []

    for row in search_results:
        metadata = row.get("metadata") or {}
        content = (row.get("content") or "")[:300]  # truncate

        context_parts.append(f"""
Source:
Company: {row.get('company')}
Topic: {row.get('topic')}

Signals:
- Recommendation: {metadata.get('recommendation')}
- Signal: {metadata.get('signal')}
- Current price: {metadata.get('current_price')}

Content summary:
{content}
""".strip())

    return "\n\n".join(context_parts)


def build_sources(search_results):
    sources = []

    for row in search_results:
        sources.append({
            "id": row.get("id"),
            "company": row.get("company"),
            "ticker": row.get("ticker"),
            "topic": row.get("topic"),
            "event_date": str(row.get("event_date")),
            "url": row.get("url"),
            "metadata": row.get("metadata")
        })

    return sources


def build_system_prompt(context_block):
    return f"""
You are a financial decision assistant.

STRICT RULES:
- Use ONLY the provided context.
- Do NOT add external knowledge.
- Do NOT invent financial metrics (no P/E, revenue, etc).
- Use signals as primary reasoning.
- Use content ONLY as supporting context.

If you mention concepts like P/E, revenue, pipeline or valuation, the answer is incorrect.

OUTPUT FORMAT:

Conclusion:
[Explain the decision clearly]

Positive signals:
- [From signals, supported by content]

Negative signals or risks:
- [Only if present]

Final advice:
[Invest / Hold / Avoid]

CONTEXT:
{context_block}
""".strip()


# 🔥 SIGNAL EXTRACTION
def extract_signals(search_results):
    signals = {
        "recommendations": [],
        "price_signal": None
    }

    for row in search_results:
        metadata = row.get("metadata") or {}

        if metadata.get("recommendation"):
            signals["recommendations"].append(metadata["recommendation"])

        if metadata.get("signal"):
            signals["price_signal"] = metadata["signal"]

    return signals


# 🔥 DECISION ENGINE
def determine_decision(signals):
    positive = 0
    negative = 0

    for rec in signals["recommendations"]:
        if rec.lower() in ["invest", "buy"]:
            positive += 1
        elif rec.lower() in ["sell"]:
            negative += 1

    if signals["price_signal"] == "BUY":
        positive += 1

    if positive > negative:
        return "Invest"
    elif negative > positive:
        return "Avoid"
    else:
        return "Hold"


def load_chat_history(storage_dir, chat_id):
    chat_history = []

    if chat_id and chat_id.lower() != "null":
        file_path = os.path.join(storage_dir, f"{chat_id}.json")
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                chat_history = json.load(f)
    else:
        chat_id = str(uuid.uuid4())

    return chat_id, chat_history


def save_chat_history(storage_dir, chat_id, chat_history):
    with open(os.path.join(storage_dir, f"{chat_id}.json"), "w", encoding="utf-8") as f:
        json.dump(chat_history, f, indent=4, ensure_ascii=False)


def call_ollama(messages_for_model):
    response = ollama.chat(model=LLM, messages=messages_for_model)
    return response["message"]["content"]


def chat_with_ollama(chat_id, user_message):
    storage_dir = chat_location
    if not os.path.exists(storage_dir):
        os.makedirs(storage_dir)

    chat_id, chat_history = load_chat_history(storage_dir, chat_id)

    search_output = hybrid_search(
        query=user_message,
        top_k=3,
        candidate_pool=15,
        topics=["news", "price"]
    )

    search_results = search_output.get("results", [])
    context_block = build_context_block(search_results)
    sources = build_sources(search_results)
    system_prompt = build_system_prompt(context_block)

    if not search_results:
        assistant_message = (
            "Ik kon geen relevante informatie vinden in de database om deze vraag betrouwbaar te beantwoorden."
        )
    else:
        # 🔥 DECISION DOOR BACKEND
        signals = extract_signals(search_results)
        decision = determine_decision(signals)

        messages_for_model = [
            {"role": "system", "content": system_prompt}
        ]

        messages_for_model.extend(chat_history)

        messages_for_model.append({
            "role": "user",
            "content": f"""
Use the context below to explain the decision.

Decision: {decision}

Instructions:
- Use signals as primary reasoning
- Use content summaries only as support
- Do NOT introduce new financial concepts

Question:
{user_message}

Structure:

Conclusion:
Explain the decision clearly.

Final advice:
{decision}
"""
        })

        try:
            assistant_message = call_ollama(messages_for_model)
        except Exception as e:
            assistant_message = f"Ollama fout: {str(e)}"

    chat_history.append({"role": "user", "content": user_message})
    chat_history.append({"role": "assistant", "content": assistant_message})

    save_chat_history(storage_dir, chat_id, chat_history)

    return {
        "chat_id": chat_id,
        "response": assistant_message,
        "sources": sources,
        "retrieval": {
            "company": search_output.get("company"),
            "ticker": search_output.get("ticker"),
            "semantic_count": search_output.get("semantic_count"),
            "keyword_count": search_output.get("keyword_count"),
            "unique_source_count": search_output.get("unique_source_count"),
            "decision": decision
        }
    }