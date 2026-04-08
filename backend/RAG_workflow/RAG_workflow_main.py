from sentence_transformers import SentenceTransformer
from RAG_workflow.semantic_vector_search import semantic_search, extract_company_and_ticker

model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")


def build_context(results):
    parts = []

    for row in results:
        parts.append(
            f"[source_id={row['id']} | topic={row['topic']} | date={row['event_date']}]\n"
            f"Content: {row['content']}\n"
            f"Metadata: {row['metadata']}"
        )

    return "\n\n".join(parts)


def build_prompt(query, context):
    return f"""
Je bent een financiële assistent.

Gebruik alleen de context hieronder.
Verzin niets en gebruik geen externe kennis.

Schrijf in correct Nederlands.

Geef exact dit format:

Conclusie:
- maximaal 2 zinnen

Positieve signalen:
- bulletpoints met bronverwijzing (source_id=...)

Negatieve signalen:
- bulletpoints met bronverwijzing (source_id=...)
- als die er niet zijn, schrijf: "Er zijn weinig duidelijke negatieve signalen in de context."

Eindadvies:
- kies één: positief / voorzichtig positief / neutraal / negatief
- leg kort uit waarom

Vraag:
{query}

Context:
{context}

Antwoord:
""".strip()


def run_rag(query: str):
    company, ticker = extract_company_and_ticker(query)

    search_output = semantic_search(
        query=query,
        model=model,
        company=company,
        ticker=ticker,
        topics=["news", "price"]
    )

    results = search_output["results"]
    context = build_context(results)
    prompt = build_prompt(query, context)

    return prompt, results