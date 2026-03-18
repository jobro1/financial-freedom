from datetime import datetime

import feedparser
from newspaper import Article
import pandas as pd
import urllib.parse
import requests
import os
import json
import yfinance as yf

tickers = {
    "Johnson & Johnson": "JNJ",
    "Pfizer": "PFE",
    "Novartis": "NVS",
    "Roche": "RHHBY",
    "Merck": "MRK",
    "AstraZeneca": "AZN"
}

# load already scraped urls
seen_urls = set()
if os.path.exists("seen_urls.txt"):
    with open("seen_urls.txt") as f:
        seen_urls = set(f.read().splitlines())

articles = []

print("Start time: " + datetime.now().strftime("%m/%d/%Y %H:%M:%S"))

for company, ticker in tickers.items():
    print("Scraping company: " + company)
    news = yf.Ticker(ticker).news

    def _get_url(item: dict) -> str | None:
        # yfinance returns varying structures; support legacy and current formats
        if isinstance(item, dict):
            if "link" in item:
                return item.get("link")
            content = item.get("content") or {}
            if isinstance(content, dict):
                # prefer clickThroughUrl, fallback to canonicalUrl
                for key in ("clickThroughUrl", "canonicalUrl"):
                    if key in content and isinstance(content[key], dict):
                        url = content[key].get("url")
                        if url:
                            return url
        return None

    def _get_title(item: dict) -> str | None:
        if isinstance(item, dict):
            if "title" in item:
                return item.get("title")
            content = item.get("content") or {}
            if isinstance(content, dict):
                return content.get("title")
        return None

    def _get_date(item: dict) -> str | None:
        # Prefer a timestamp if provided; otherwise fall back to ISO datetime
        if isinstance(item, dict) and "providerPublishTime" in item:
            try:
                return datetime.fromtimestamp(item["providerPublishTime"]).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                pass
        content = item.get("content") or {}
        if isinstance(content, dict):
            pub_date = content.get("pubDate")
            if isinstance(pub_date, str):
                try:
                    # strip Z from end so fromisoformat can parse
                    if pub_date.endswith("Z"):
                        pub_date = pub_date[:-1]
                    return datetime.fromisoformat(pub_date).strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    pass
        return None

    for item in news:
        url = _get_url(item)
        if not url:
            # Unknown item format; skip it
            continue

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
                "topic": "news",
                "title": _get_title(item) or "",
                "text": article.text,
                "url": final_url,
                "date": _get_date(item) or ""
            })
            seen_urls.add(final_url)
        except Exception:
            continue

# save results
df = pd.DataFrame(articles)
if not df.empty:
    if os.path.exists("pharma_news.csv"):
        df.to_csv("pharma_news.csv", mode="a", header=False, index=False)
    else:
        df.to_csv("pharma_news.csv", index=False)

# Save a JSONL file suitable for Ollama fine-tuning
# Each line is a JSON object with prompt and completion.

def _recommendation_from_text(title: str, text: str) -> tuple[str, str]:
    # Simple heuristic rules to generate a recommendation label and reasoning.
    # This is for training data; the model can learn from these patterns.
    negative_keywords = [
        "drop",
        "slides",
        "down",
        "fall",
        "lawsuit",
        "recall",
        "delay",
        "miss",
        "cut",
        "pulled",
        "fraud",
        "investigation",
        "warning",
        "decline",
        "loss",
        "default",
    ]
    positive_keywords = [
        "rise",
        "up",
        "gain",
        "beats",
        "record",
        "strong",
        "surge",
        "approve",
        "win",
        "acquire",
        "expands",
        "growth",
        "upgrade",
        "buy",
        "revenue",
        "profit",
    ]

    text_low = "".join((title or "", " ", text or "")).lower()

    for kw in negative_keywords:
        if kw in text_low:
            return (
                "Pull Out",
                f"Detected negative signal '{kw}' in the article text/title."
            )

    for kw in positive_keywords:
        if kw in text_low:
            return (
                "Invest",
                f"Detected positive signal '{kw}' in the article text/title."
            )

    return ("Hold", "No strong positive or negative signal detected in the article text/title.")


if articles:
    with open("ollama_training_data.jsonl", "a", encoding="utf-8") as f:
        for article in articles:
            title = article.get("title", "")
            text = article.get("text", "")
            rec, reason = _recommendation_from_text(title, text)

            prompt = (
                "You are a financial analyst.\n"
                "Read the following news article and decide whether an investor should Invest, Hold, or Pull Out of the company.\n"
                "Provide a one-line recommendation and a brief reasoning.\n\n"
                f"Company: {article['company']}\n"
                f"Title: {title}\n\n"
                f"Article:\n{text}\n\n"
                "Recommendation:"
            )

            completion = (
                f"{rec}\n"
                f"Reason: {reason}\n"
            )

            record = {"prompt": prompt, "completion": completion}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

with open("seen_urls.txt", "w", encoding="utf-8") as f:
    for url in seen_urls:
        f.write(url + "\n")

print("New articles added:", len(df))

print("End time: " + datetime.now().strftime("%m/%d/%Y %H:%M:%S"))