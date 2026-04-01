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