from datetime import datetime

import feedparser
from newspaper import Article
import pandas as pd
import urllib.parse
import requests
import os

companies = [
    "Johnson & Johnson",
    # "Pfizer",
    # "Novartis",
    # "Roche",
    # "Merck",
    # "AstraZeneca"
]

topics = [
    "FDA approval",
    "clinical trial",
    "acquisition",
    "lawsuit",
    "drug launch"
]

# load already scraped urls
seen_urls = set()
if os.path.exists("seen_urls.txt"):
    with open("seen_urls.txt") as f:
        seen_urls = set(f.read().splitlines())

articles = []

print("Start time: " + datetime.now().strftime("%m/%d/%Y %H:%M:%S"))

for company in companies:
    print("Scraping company: " + company)
    for topic in topics:
        print("Scraping topic: " + topic)

        query = f"{company} {topic}"
        encoded_query = urllib.parse.quote(query)

        rss_url = f"https://news.google.com/rss/search?q={encoded_query}&hl=en-US&gl=US&ceid=US:en"
        feed = feedparser.parse(rss_url)

        for entry in feed.entries:

            url = entry.link

            # skip if already scraped
            if url in seen_urls:
                continue

            try:
                # follow redirect to original article
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
                final_url = r.url

                article = Article(final_url)
                article.download()
                article.parse()

                if not article.text.strip():
                    # skip if text is still empty
                    continue

                articles.append({
                    "company": company,
                    "topic": topic,
                    "title": article.title,
                    "text": article.text,
                    "url": final_url,
                    "date": entry.published
                })

                seen_urls.add(final_url)

            except:
                continue

# save results
df = pd.DataFrame(articles)
if not df.empty:
    if os.path.exists("pharma_news.csv"):
        df.to_csv("pharma_news.csv", mode="a", header=False, index=False)
    else:
        df.to_csv("pharma_news.csv", index=False)

with open("seen_urls.txt", "w") as f:
    for url in seen_urls:
        f.write(url + "\n")

print("New articles added:", len(df))

print("End time: " + datetime.now().strftime("%m/%d/%Y %H:%M:%S"))