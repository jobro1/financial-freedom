import os
import sys
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer
import psycopg2
from psycopg2.extras import RealDictCursor

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

if BACKEND_DIR not in sys.path:
    sys.path.append(BACKEND_DIR)

from utils.logger import setup_logger

logger = setup_logger("mira.semantic")

load_dotenv()


def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASS"),
        port=os.getenv("DB_PORT"),
        sslmode="require"
    )


COMPANY_MAP = {
    "johnson & johnson": ("Johnson & Johnson", "JNJ"),
    "jnj": ("Johnson & Johnson", "JNJ"),

    "pfizer": ("Pfizer", "PFE"),
    "pfe": ("Pfizer", "PFE"),

    "novartis": ("Novartis", "NVS"),
    "nvs": ("Novartis", "NVS"),

    "roche": ("Roche", "RHHBY"),
    "rhhby": ("Roche", "RHHBY"),

    "merck": ("Merck", "MRK"),
    "mrk": ("Merck", "MRK"),

    "astrazeneca": ("AstraZeneca", "AZN"),
    "azn": ("AstraZeneca", "AZN"),
}


def extract_company_and_ticker(query: str):
    query_lower = query.lower()

    for key in sorted(COMPANY_MAP.keys(), key=len, reverse=True):
        if key in query_lower:
            company, ticker = COMPANY_MAP[key]
            logger.info(
                f"Semantic entity extraction | query={query} | company={company} | ticker={ticker}"
            )
            return company, ticker

    logger.info(
        f"Semantic entity extraction | query={query} | company=None | ticker=None"
    )
    return None, None


def embed_query(query, model):
    import time

    query_text = query or ""
    query_preview = query_text[:100].replace("\n", " ")
    model_name = getattr(model, "_model_card_vars", {}).get("model_id", "unknown_model")
    device = str(getattr(model, "device", "unknown_device"))

    logger.info(
        f"Embedding started | query_preview={query_preview} | "
        f"query_length={len(query_text)} | model={model_name} | device={device}"
    )

    try:
        start_time = time.time()

        embedding = model.encode(query_text).tolist()

        duration = round(time.time() - start_time, 3)
        dims = len(embedding)

        logger.info(
            f"Embedding completed | query_preview={query_preview} | "
            f"embedding_dimensions={dims} | duration_seconds={duration}"
        )

        if embedding:
            logger.info(
                f"Embedding stats | query_preview={query_preview} | "
                f"min_value={min(embedding):.6f} | max_value={max(embedding):.6f} | "
                f"sample_values={embedding[:5]}"
            )
        else:
            logger.warning(
                f"Embedding completed but empty | query_preview={query_preview}"
            )

        return embedding

    except Exception as e:
        logger.exception(
            f"Embedding failed | query_preview={query_preview} | error={str(e)}"
        )
        raise


def get_source_key(row):
    if row["url"] and str(row["url"]).strip():
        return row["url"]
    return f"{row['topic']}_{row['id']}"


def is_relevant_to_company(row, company, ticker):
    content = (row.get("content") or "").lower()
    company_lower = (company or "").lower()
    ticker_lower = (ticker or "").lower()

    return company_lower in content or ticker_lower in content


def pick_best_unique(rows, amount, used_ids=None, used_sources=None):
    if used_ids is None:
        used_ids = set()
    if used_sources is None:
        used_sources = set()

    selected = []

    for row in rows:
        source_key = get_source_key(row)

        if row["id"] in used_ids:
            continue
        if source_key in used_sources:
            continue

        selected.append(row)
        used_ids.add(row["id"])
        used_sources.add(source_key)

        if len(selected) >= amount:
            break

    return selected


def semantic_search_candidates(
    query,
    model,
    candidate_pool=15,
    company=None,
    ticker=None,
    topics=None
):
    """
    Haalt een ranked lijst van semantic candidates op uit de vector database.
    """
    query_embedding = embed_query(query, model)

    filters = []
    params = {
        "query_embedding": query_embedding,
        "candidate_pool": candidate_pool
    }

    if ticker:
        filters.append("ticker = %(ticker)s")
        params["ticker"] = ticker
    elif company:
        filters.append("company = %(company)s")
        params["company"] = company

    if topics:
        filters.append("topic = ANY(%(topics)s)")
        params["topics"] = topics

    where_clause = ""
    if filters:
        where_clause = "WHERE " + " AND ".join(filters)

    sql = f"""
        SELECT
            id,
            company,
            ticker,
            topic,
            event_date,
            content,
            url,
            metadata,
            1 - (embedding <=> %(query_embedding)s::vector) AS similarity
        FROM financial_insights
        {where_clause}
        ORDER BY embedding <=> %(query_embedding)s::vector
        LIMIT %(candidate_pool)s;
    """

    logger.info(
        f"Semantic DB query started | query={query} | company={company} | ticker={ticker} | topics={topics} | candidate_pool={candidate_pool}"
    )

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            candidates = cur.fetchall()
    finally:
        conn.close()

    logger.info(
        f"Semantic DB query completed | raw_candidates={len(candidates)}"
    )

    # Extra zekerheid op row-niveau
    if ticker:
        candidates = [row for row in candidates if row.get("ticker") == ticker]
    elif company:
        candidates = [row for row in candidates if row.get("company") == company]

    logger.info(
        f"Semantic entity filtering completed | remaining_candidates={len(candidates)}"
    )

    if candidates:
        logger.info(
            f"Semantic candidates ready | remaining_candidates={len(candidates)} | best_similarity={candidates[0].get('similarity')}"
        )

        for idx, row in enumerate(candidates[:5], start=1):
            logger.info(
                f"Semantic candidate {idx} | "
                f"id={row.get('id')} | "
                f"company={row.get('company')} | "
                f"ticker={row.get('ticker')} | "
                f"topic={row.get('topic')} | "
                f"similarity={row.get('similarity')} | "
                f"url={row.get('url')}"
            )
    else:
        logger.warning("Semantic candidates ready | no candidates available")

    return candidates


def semantic_search(query, model, top_k=3, candidate_pool=15, company=None, ticker=None, topics=None):
    """
    Bestaande semantic search met business rules:
    - voorkeur voor 1 price
    - voorkeur voor 2 news
    - minimaal top_k resultaten
    - zo veel mogelijk unieke bronnen
    """
    logger.info(
        f"Semantic search started | query={query} | top_k={top_k} | candidate_pool={candidate_pool} | company={company} | ticker={ticker} | topics={topics}"
    )

    candidates = semantic_search_candidates(
        query=query,
        model=model,
        candidate_pool=candidate_pool,
        company=company,
        ticker=ticker,
        topics=topics
    )

    if not candidates:
        logger.warning(
            f"Semantic search returned no candidates | query={query}"
        )
        return {
            "results": [],
            "candidate_count": 0,
            "unique_source_count": 0
        }

    news_rows = [row for row in candidates if row["topic"] == "news"]
    price_rows = [row for row in candidates if row["topic"] == "price"]
    other_rows = [row for row in candidates if row["topic"] not in ("news", "price")]

    used_ids = set()
    used_sources = set()
    selected = []

    selected += pick_best_unique(price_rows, 1, used_ids, used_sources)
    selected += pick_best_unique(news_rows, 2, used_ids, used_sources)

    if len(selected) < top_k:
        selected += pick_best_unique(news_rows, top_k - len(selected), used_ids, used_sources)

    if len(selected) < top_k:
        selected += pick_best_unique(price_rows, top_k - len(selected), used_ids, used_sources)

    if len(selected) < top_k:
        selected += pick_best_unique(other_rows, top_k - len(selected), used_ids, used_sources)

    if len(selected) < top_k:
        for row in candidates:
            if row["id"] not in used_ids:
                selected.append(row)
                used_ids.add(row["id"])
            if len(selected) >= top_k:
                break

    unique_source_count = len({get_source_key(r) for r in selected})

    logger.info(
        f"Semantic search completed | query={query} | candidate_count={len(candidates)} | selected_count={len(selected)} | unique_source_count={unique_source_count}"
    )

    for idx, row in enumerate(selected, start=1):
        logger.info(
            f"Semantic selected result {idx} | "
            f"id={row.get('id')} | "
            f"company={row.get('company')} | "
            f"ticker={row.get('ticker')} | "
            f"topic={row.get('topic')} | "
            f"similarity={row.get('similarity')} | "
            f"url={row.get('url')}"
        )

    return {
        "results": selected,
        "candidate_count": len(candidates),
        "unique_source_count": unique_source_count
    }


if __name__ == "__main__":
    model = SentenceTransformer(os.getenv("EMBEDDING_MODEL"), device="cpu")

    query = "Moet ik investeren in Pfizer?"

    company, ticker = extract_company_and_ticker(query)

    print("Herkend bedrijf:", company)
    print("Herkende ticker:", ticker)

    search_output = semantic_search(
        query=query,
        model=model,
        top_k=3,
        candidate_pool=15,
        company=company,
        ticker=ticker,
        topics=["news", "price"]
    )

    results = search_output["results"]

    print(f"\nKandidaten opgehaald: {search_output['candidate_count']}")
    print(f"Aantal resultaten: {len(results)}")
    print(f"Aantal unieke bronnen: {search_output['unique_source_count']}")

    for i, row in enumerate(results, start=1):
        print(f"\nResultaat {i}")
        print("ID:", row["id"])
        print("Company:", row["company"])
        print("Ticker:", row["ticker"])
        print("Topic:", row["topic"])
        print("Datum:", row["event_date"])
        print("URL:", row["url"])
        print("Similarity:", round(row.get("similarity", 0), 4))
        print("Content:", row["content"])
        print("Metadata:", row["metadata"])