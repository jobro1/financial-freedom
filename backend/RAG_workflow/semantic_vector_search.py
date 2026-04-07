from sentence_transformers import SentenceTransformer
import psycopg2

conn = psycopg2.connect(
    host="financialfreedomdbserver.postgres.database.azure.com",
    database="postgres",
    user="financialfreedomdbadmin",
    password="8f56K;|Rr]nJ",
    port=5432,
    sslmode="require"
)

cur = conn.cursor()
cur.close()
conn.close()


def embed_query(query, model):
    return model.encode(query)


if __name__ == "__main__":
    model = SentenceTransformer('all-MiniLM-L6-v2', device='cpu')

    query = "Moet ik investeren in Pfizer?"
    emb_query = embed_query(query, model)

    # Testprints:
    # print("Lengte embedding:", len(emb_query))
    # print("Eerste 5 waarden:", emb_query[:5])
    # print("Type van de embedding:", type(emb_query))