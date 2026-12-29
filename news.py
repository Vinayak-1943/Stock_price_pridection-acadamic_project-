# news.py - Fetch Yahoo Finance news + sentiment
import feedparser
from textblob import TextBlob

def _yahoo_rss_url(ticker):
    return f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"

def fetch_news_and_sentiment(ticker, max_items=15):
    """
    Fetches news from Yahoo Finance RSS feed and performs sentiment analysis.
    Returns a list of:
    {
        "title": "...",
        "polarity": ...,
        "label": "Positive/Neutral/Negative"
    }
    """
    try:
        feed = feedparser.parse(_yahoo_rss_url(ticker))
        entries = feed.get("entries", [])[:max_items]

        news_list = []

        for item in entries:
            title = item.get("title", "")
            polarity = TextBlob(title).sentiment.polarity

            if polarity > 0.05:
                label = "Positive"
            elif polarity < -0.05:
                label = "Negative"
            else:
                label = "Neutral"

            news_list.append({
                "title": title,
                "polarity": round(float(polarity), 3),
                "label": label,
                "link": item.get("link", ""),
                "published": item.get("published", ""),
                "summary": item.get("summary", ""),
            })

        return news_list

    except Exception as e:
        print("News error:", e)
        return []
