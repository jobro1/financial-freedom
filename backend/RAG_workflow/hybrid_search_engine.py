import os
import sys
from sentence_transformers import SentenceTransformer
from datetime import datetime

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

if CURRENT_DIR not in sys.path:
    sys.path.append(CURRENT_DIR)

if BACKEND_DIR not in sys.path:
    sys.path.append(BACKEND_DIR)

import semantic_vector_search as svs
import keyword_based_search as kbs
from utils.logger import setup_logger

logger = setup_logger("mira.hybrid")

model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")

def parse_event_date(value):
    if value is None:
        return datetime.min

    if isinstance(value, datetime):
        return value

    try:
        return datetime.fromisoformat(str(value))
    except Exception:
        return datetime.min

def reciprocal_rank_fusion(rankings, k=60):
    """
    Combineert meerdere ranked lijsten met Reciprocal Rank Fusion (RRF).

    rankings: lijst van ranked lists, bijvoorbeeld:
        [semantic_candidates, keyword_candidates]

    score per document:
        1 / (k + rank)

    Hoe hoger in meerdere rankings, hoe hoger de fused score.
    """
    fused_scores = {}

    for ranking in rankings:
        for rank, row in enumerate(ranking, start=1):
            doc_id = row["id"]
            fused_scores[doc_id] = fused_scores.get(doc_id, 0) + (1 / (k + rank))

    return fused_scores


def pick_hybrid_balanced_results(ranked_rows, top_k):
    """
    Past business rules toe op de gefuseerde ranking:
    - prijsrow = altijd nieuwste price row
    - voorkeur voor 2 news
    - aanvullen met overige resultaten indien nodig
    - zo veel mogelijk unieke bronnen
    """
    news_rows = [row for row in ranked_rows if row["topic"] == "news"]
    price_rows = [row for row in ranked_rows if row["topic"] == "price"]
    other_rows = [row for row in ranked_rows if row["topic"] not in ("news", "price")]

    # BELANGRIJK: forceer nieuwste price row
    price_rows = sorted(
        price_rows,
        key=lambda row: parse_event_date(row.get("event_date")),
        reverse=True
    )

    used_ids = set()
    used_sources = set()
    selected = []

    selected += svs.pick_best_unique(price_rows, 1, used_ids, used_sources)

    selected += svs.pick_best_unique(news_rows, 2, used_ids, used_sources)

    if len(selected) < top_k:
        selected += svs.pick_best_unique(
            news_rows,
            top_k - len(selected),
            used_ids,
            used_sources
        )

    if len(selected) < top_k:
        selected += svs.pick_best_unique(
            price_rows,
            top_k - len(selected),
            used_ids,
            used_sources
        )

    if len(selected) < top_k:
        selected += svs.pick_best_unique(
            other_rows,
            top_k - len(selected),
            used_ids,
            used_sources
        )

    if len(selected) < top_k:
        for row in ranked_rows:
            if row["id"] not in used_ids:
                selected.append(row)
                used_ids.add(row["id"])
            if len(selected) >= top_k:
                break

    return selected


def hybrid_search(query, top_k=3, candidate_pool=15, topics=None):
    """
    Combineert semantic search en BM25 keyword search via RRF.
    """
    logger.info(
        f"Hybrid search started | query={query} | top_k={top_k} | candidate_pool={candidate_pool} | topics={topics}"
    )

    company, ticker = svs.extract_company_and_ticker(query)

    logger.info(
        f"Entity detection completed | query={query} | company={company} | ticker={ticker}"
    )

    semantic_candidates = svs.semantic_search_candidates(
        query=query,
        model=model,
        candidate_pool=candidate_pool,
        company=company,
        ticker=ticker,
        topics=topics
    )

    logger.info(
        f"Semantic candidates found | count={len(semantic_candidates)}"
    )

    bm25_rows = kbs.get_content(company=company, ticker=ticker)

    if topics:
        bm25_rows = [row for row in bm25_rows if row["topic"] in topics]

    logger.info(
        f"Keyword source rows loaded | count={len(bm25_rows)}"
    )

    keyword_candidates = kbs.keyword_search_candidates(
        query=query,
        rows=bm25_rows,
        candidate_pool=candidate_pool
    )

    logger.info(
        f"Keyword candidates found | count={len(keyword_candidates)}"
    )

    if not semantic_candidates and not keyword_candidates:
        logger.warning(f"No candidates found | query={query}")
        return {
            "query": query,
            "company": company,
            "ticker": ticker,
            "semantic_count": 0,
            "keyword_count": 0,
            "unique_source_count": 0,
            "results": []
        }

    fused_scores = reciprocal_rank_fusion([semantic_candidates, keyword_candidates])

    id_to_row = {}

    for row in semantic_candidates:
        id_to_row[row["id"]] = row

    for row in keyword_candidates:
        if row["id"] not in id_to_row:
            id_to_row[row["id"]] = row

    ranked_rows = sorted(
        id_to_row.values(),
        key=lambda row: (
            fused_scores.get(row["id"], 0),
            row.get("similarity", 0)
        ),
        reverse=True
    )

    # Harde eindfilter op gevraagde entity
    if ticker:
        ranked_rows = [row for row in ranked_rows if row.get("ticker") == ticker]
    elif company:
        ranked_rows = [row for row in ranked_rows if row.get("company") == company]

    logger.info(
        f"Ranked rows after hard entity filter | company={company} | ticker={ticker} | count={len(ranked_rows)}"
    )

    selected = pick_hybrid_balanced_results(ranked_rows, top_k=top_k)
    unique_source_count = len({svs.get_source_key(r) for r in selected})

    logger.info(
        f"Hybrid search completed | company={company} | ticker={ticker} | "
        f"semantic_count={len(semantic_candidates)} | "
        f"keyword_count={len(keyword_candidates)} | "
        f"selected_count={len(selected)} | "
        f"unique_source_count={unique_source_count}"
    )

    for idx, row in enumerate(selected, start=1):
        logger.info(
            f"Hybrid selected result {idx} | "
            f"id={row.get('id')} | "
            f"company={row.get('company')} | "
            f"ticker={row.get('ticker')} | "
            f"topic={row.get('topic')} | "
            f"similarity={row.get('similarity')} | "
            f"url={row.get('url')}"
        )

    return {
        "query": query,
        "company": company,
        "ticker": ticker,
        "semantic_count": len(semantic_candidates),
        "keyword_count": len(keyword_candidates),
        "unique_source_count": unique_source_count,
        "results": selected
    }


if __name__ == "__main__":
    query = "Moet ik investeren in Pfizer gezien hun omzettrend en dividend?"

    output = hybrid_search(
        query=query,
        top_k=3,
        candidate_pool=15,
        topics=["news", "price"]
    )

    print("Query:", output["query"])
    print("Bedrijf:", output["company"])
    print("Ticker:", output["ticker"])
    print("Semantic candidates:", output["semantic_count"])
    print("Keyword candidates:", output["keyword_count"])
    print("Unieke bronnen:", output["unique_source_count"])

    for i, row in enumerate(output["results"], start=1):
        print(f"\nResultaat {i}")
        print("ID:", row["id"])
        print("Company:", row["company"])
        print("Ticker:", row["ticker"])
        print("Topic:", row["topic"])
        print("Datum:", row["event_date"])
        print("URL:", row["url"])
        print("Similarity:", round(row.get("similarity", 0), 4))
        print("Content:", row["content"][:300], "...")
        print("Metadata:", row["metadata"])