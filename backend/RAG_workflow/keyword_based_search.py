from pprint import pprint
import psycopg2
from psycopg2.extras import RealDictCursor
import os
import re
from nltk.tokenize import word_tokenize
from rank_bm25 import BM25Okapi
from nltk.corpus import stopwords
from dotenv import load_dotenv
from semantic_vector_search import get_source_key


load_dotenv()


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


def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASS"),
        port=os.getenv("DB_PORT"),
        sslmode="require"
    )


def extract_companies(query):
    """
    Deze functie checkt of er bedrijven uit de company map genoemd
    worden in de query en slaat deze op in een lijst.
    :param query: De query die is ingevoerd door de user in de UI.
    :return: De gevonden bedrijven als lijst.
    """
    found_entities = []

    for key, (company, ticker) in COMPANY_MAP.items():
        if key in query.lower():
            if (company, ticker) not in found_entities:
                found_entities.append((company, ticker))

    return found_entities


def tokenize(text):
    """
    Deze functie deelt de meegegeven tekst op in tokens. Stopwoorden
    en tokens kleiner dan 2 karakters worden eruit gefilterd.
    worden eruit gefilterd.
    :param text: Tekst om te tokenizen.
    :return: Lijst met de tokens.
    """
    if not text:
        return []
    text = text.lower().replace(',', '.')
    text = re.sub(r'[^a-z0-9.]', ' ', text)
    stop_words = set(stopwords.words('english'))

    tokens = word_tokenize(text)
    filtered_tokens = [word for word in tokens if
                       word not in stop_words and (len(word) > 1 or
                                                   word.isdigit())]
    return filtered_tokens


def get_content(found_companies):
    """
    Deze functie filters rijen uit de vector database op bedrijf als
    er in de query bedrijven werden genoemd. Als er geen bedrijven in de
    query genoemd worden, wordt de meest recente algemene data opgehaald
    (grootte van LIMIT).
    :param found_companies: De lijst met gevonden bedrijven in de query.
    Als er geen bedrijven in de query werden gevonden is deze leeg.
    :return: Dictionary met opgehaalde rijen uit de database.
    """
    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if found_companies:
                tickers = [e[1] for e in found_companies]
                sql = """
                    SELECT id, company, ticker, topic, event_date, 
                    content, url, metadata 
                    FROM financial_insights 
                    WHERE ticker = ANY(%s)
                    ORDER BY event_date DESC
                """
                cur.execute(sql, (tickers,))
            else:
                sql = """
                    SELECT id, company, ticker, topic, event_date, content, url, metadata 
                    FROM financial_insights 
                    ORDER BY event_date DESC 
                    LIMIT 500
                """
                cur.execute(sql)

            rows = cur.fetchall()
    finally:
        conn.close()

    # pprint(rows[:5])
    return rows


def keyword_based_search(query, rows, top_k):
    """
    Zoekt de meest relevante bronnen op basis van keyword matches met
    BM25 algoritme. Filtert dubbele resultaten en geeft de top_k unieke
    resultaten terug (zo veel mogelijk uit verschillende bronnen).
    :param query: De user query.
    :param rows: Opgehaalde data uit de database.
    :param top_k: Aantal resultaten om te tonen.
    :return: De rijen met de hoogste BM25 score worden gereturnt.
    """
    corpus_texts = [row["content"] for row in rows]
    tokenized_corpus = [tokenize(doc) for doc in corpus_texts]
    # pprint(tokenized_corpus[:5])

    bm25 = BM25Okapi(tokenized_corpus)
    tokenized_query = tokenize(query)

    candidates = bm25.get_top_n(tokenized_query, rows, n=min(15, len(rows))) # minimaal 15, maar alles als je minder data hebt.

    used_ids = set()
    used_sources = set()

    selected = []
    for row in candidates:
        source_key = get_source_key(row) # gebruik hier functie uit semantic_vector_search.py

        if row["id"] in used_ids:
            continue
        if source_key in used_sources:
            continue

        selected.append(row)
        used_ids.add(row["id"])
        used_sources.add(source_key)

        if len(selected) >= top_k:
            break

    # Fallback: als we geen 3 unieke bronnen hebben, vul aan met wat er over is
    if len(selected) < top_k:
        for row in candidates:
            if row["id"] not in used_ids:
                selected.append(row)
                used_ids.add(row["id"])
            if len(selected) >= top_k:
                break

    return selected


def main():
    query = "Should I invest in Pfizer considering their revenue trends and dividend sustainability?"
    # query = "What are the general market trends?" # Query zonder bedrijven
    found_companies = extract_companies(query)
    rows = get_content(found_companies)

    if not rows:
        print("No data found in database.")
        return

    results = keyword_based_search(query, rows, top_k=3)

    print(f"\nDetected companies: {[c[0] for c in found_companies] if
        found_companies else 'None'}")
    print(f"Found results ({len(results)}):")
    for i, res in enumerate(results, start=1):
        print(f"\nResult {i}:")
        print(f"Company: {res['company']} ({res['ticker']})")
        print(f"URL: {res['url']}")
        advies = res.get('metadata', {}).get('recommendation',
                                             'No recommendation')
        print(f"Analist advice: {advies}")
        print(f"Content: {res['content'][:200]}...")

main()