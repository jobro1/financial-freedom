import json
import uuid
import os
import sys
import ollama
import time

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

if BACKEND_DIR not in sys.path:
    sys.path.append(BACKEND_DIR)

from RAG_workflow.hybrid_search_engine import hybrid_search
from utils.logger import setup_logger

logger = setup_logger("mira.llm")

LLM = "gemma3:1b"
chat_location = "./chats/"


def is_financial_query(query: str) -> bool:
    query_lower = query.lower()

    finance_keywords = [
        "invest", "investment", "stock", "stocks", "share", "shares",
        "price", "market", "dividend", "revenue", "earnings", "profit",
        "loss", "news", "financial", "company", "ticker", "buy", "sell",
        "hold", "trend", "valuation", "performance",

        "pfizer", "pfe",
        "johnson & johnson", "johnson", "jnj",
        "novartis", "nvs",
        "roche", "rhhby",
        "merck", "mrk",
        "astrazeneca", "azn"
    ]

    return any(keyword in query_lower for keyword in finance_keywords)


def build_context_block(search_results):
    if not search_results:
        return "No context available."

    context_parts = []

    for row in search_results:
        metadata = row.get("metadata") or {}
        content = (row.get("content") or "")[:300]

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
- Do NOT invent financial metrics (no P/E, revenue, etc.).
- Use signals as primary reasoning.
- Use content ONLY as supporting context.
- If the question is not financial or not supported by the retrieved context, say that the question is outside the scope of this application.
- Never give an investment recommendation unless the context clearly supports it.

If you mention concepts like P/E, revenue, pipeline or valuation without them appearing in the context, the answer is incorrect.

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


def determine_decision(signals):
    positive = 0
    negative = 0

    for rec in signals["recommendations"]:
        rec_lower = rec.lower()
        if rec_lower in ["invest", "buy"]:
            positive += 1
        elif rec_lower in ["sell", "avoid"]:
            negative += 1

    if signals["price_signal"] == "BUY":
        positive += 1
    elif signals["price_signal"] == "SELL":
        negative += 1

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

def extract_company_and_ticker_from_message(message: str):
    from RAG_workflow.semantic_vector_search import extract_company_and_ticker
    return extract_company_and_ticker(message)


def get_last_company_from_history(chat_history):
    for message in reversed(chat_history):
        if message.get("role") == "user":
            company, ticker = extract_company_and_ticker_from_message(
                message.get("content", "")
            )
            if company or ticker:
                return company, ticker
    return None, None


def build_out_of_scope_response(chat_id, chat_history, storage_dir, user_message):
    assistant_message = (
        "This question is outside the scope of this application. "
        "Please ask a question about a company, stock, price trend, dividend, or financial news."
    )

    logger.info(
        f"Out of scope question | chat_id={chat_id} | message={user_message}"
    )

    chat_history.append({"role": "user", "content": user_message})
    chat_history.append({"role": "assistant", "content": assistant_message})

    save_chat_history(storage_dir, chat_id, chat_history)

    return {
        "chat_id": chat_id,
        "response": assistant_message,
        "sources": [],
        "retrieval": {
            "company": None,
            "ticker": None,
            "semantic_count": 0,
            "keyword_count": 0,
            "unique_source_count": 0,
            "decision": None
        }
    }


def chat_with_ollama(chat_id, user_message):
    request_start = time.time()

    storage_dir = chat_location
    if not os.path.exists(storage_dir):
        os.makedirs(storage_dir)

    chat_id, chat_history = load_chat_history(storage_dir, chat_id)

    current_company, current_ticker = extract_company_and_ticker_from_message(user_message)
    last_company, last_ticker = get_last_company_from_history(chat_history)

    if current_ticker and last_ticker and current_ticker != last_ticker:
        logger.info(
            f"Ticker switch detected, resetting chat history | "
            f"chat_id={chat_id} | old_ticker={last_ticker} | new_ticker={current_ticker}"
        )
        chat_history = []

    logger.info(
        f"Incoming chat request | chat_id={chat_id} | message={user_message}"
    )

    if not is_financial_query(user_message):
        return build_out_of_scope_response(
            chat_id=chat_id,
            chat_history=chat_history,
            storage_dir=storage_dir,
            user_message=user_message
        )

    logger.info(f"Question accepted for retrieval | chat_id={chat_id}")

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
    decision = None

    logger.info(
        f"Retrieval completed | chat_id={chat_id} | "
        f"company={search_output.get('company')} | "
        f"ticker={search_output.get('ticker')} | "
        f"semantic_count={search_output.get('semantic_count')} | "
        f"keyword_count={search_output.get('keyword_count')} | "
        f"unique_source_count={search_output.get('unique_source_count')} | "
        f"selected_results={len(search_results)}"
    )

    for idx, row in enumerate(search_results, start=1):
        logger.info(
            f"Retrieved chunk {idx} | chat_id={chat_id} | "
            f"id={row.get('id')} | company={row.get('company')} | "
            f"ticker={row.get('ticker')} | topic={row.get('topic')} | "
            f"similarity={row.get('similarity')} | url={row.get('url')}"
        )

    logger.info(
        f"Context added to prompt | chat_id={chat_id} | "
        f"context_blocks={len(search_results)} | context_length={len(context_block)}"
    )

    if not search_results:
        assistant_message = (
            "I could not find relevant information in the database to reliably answer this question."
        )
        logger.warning(f"No search results found | chat_id={chat_id}")
    else:
        signals = extract_signals(search_results)
        decision = determine_decision(signals)

        logger.info(
            f"Decision determined | chat_id={chat_id} | decision={decision} | "
            f"recommendations={signals.get('recommendations')} | "
            f"price_signal={signals.get('price_signal')}"
        )

        messages_for_model = [
            {"role": "system", "content": system_prompt}
        ]

        recent_history = chat_history[-4:] if chat_history else []
        messages_for_model.extend(recent_history)

        messages_for_model.append({
            "role": "user",
            "content": f"""
Use the context below to explain the decision.

Decision: {decision}

Instructions:
- Use signals as primary reasoning
- Use content summaries only as support
- Do NOT introduce new financial concepts
- If the context is not clearly relevant to the user question, say the question is outside scope

Question:
{user_message}

Structure:

Conclusion:
Explain the decision clearly.

Positive signals:
- Only include these if present in the context

Negative signals or risks:
- Only include these if present in the context

Final advice:
{decision}
"""
        })

        try:
            logger.info(f"Calling Ollama | chat_id={chat_id} | model={LLM}")
            assistant_message = call_ollama(messages_for_model)
            assistant_message = assistant_message.strip()

            if "Final advice:" not in assistant_message:
                assistant_message += f"\n\nFinal advice:\n{decision}"

            logger.info(
                f"Ollama response generated | chat_id={chat_id} | response_length={len(assistant_message)}"
            )
        except Exception as e:
            logger.exception(
                f"Ollama error | chat_id={chat_id} | error={str(e)}"
            )
            assistant_message = f"Ollama fout: {str(e)}"

    chat_history.append({"role": "user", "content": user_message})
    chat_history.append({"role": "assistant", "content": assistant_message})

    save_chat_history(storage_dir, chat_id, chat_history)

    total_duration = round(time.time() - request_start, 2)

    logger.info(
        f"Chat completed | chat_id={chat_id} | total_duration_seconds={total_duration} | "
        f"sources_count={len(sources)}"
    )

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