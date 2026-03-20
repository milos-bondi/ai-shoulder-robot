from __future__ import annotations

from typing import List, Dict, Optional
import requests
import xml.etree.ElementTree as ET
import re
import concurrent.futures

# Nuove Fonti Autorevoli Internazionali
RSS_FEEDS = {
    "geopolitics_world": [
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "https://www.theguardian.com/world/rss",
        "https://www.reutersagency.com/feed/?best-topics=world&post_type=best",
        "https://apnews.com/hub/ap-top-news?output=rss",
    ],
    "economics_business": [
        "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
        "https://feeds.a.dj.com/rss/WSJcomUSBusiness.xml", # Wall Street Journal
        "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
        "https://www.ft.com/?format=rss", # Financial Times
    ],
    "tech_science": [
        "https://techcrunch.com/feed/",
        "https://www.wired.com/feed/rss",
        "https://www.theverge.com/rss/index.xml",
        "https://www.nature.com/nature.rss",
        "https://www.sciencedaily.com/rss/all.xml",
        "https://spectrum.ieee.org/feeds/feed.rss", # IEEE Spectrum
    ]
}

# Parole chiave per dare più peso (ranking) agli articoli importanti
IMPORTANT_KEYWORDS = {
    "geopolitics_world": ["war", "election", "crisis", "nato", "israel", "gaza", "ukraine", "russia", "china", "usa", "un", "diplomacy"],
    "economics_business": ["inflation", "rates", "fed", "ecb", "market", "stocks", "merger", "bankruptcy", "crypto", "oil", "gdp"],
    "tech_science": ["ai", "artificial intelligence", "openai", "space", "nasa", "breakthrough", "quantum", "robotics", "discovery", "cancer", "fusion"]
}

LOW_PRIORITY = ["celebrity", "hollywood", "gossip", "royal", "movie", "review", "opinion"]


def _clean_html(text: str) -> str:
    return re.sub("<.*?>", "", text or "").strip()


def _score_news(item: Dict, target_category: str) -> float:
    title = item["title"].lower()
    snippet = item["snippet"].lower()
    score: float = 0.0

    # Premia le parole chiave della categoria target
    keywords = IMPORTANT_KEYWORDS.get(target_category, [])
    for word in keywords:
        if word in title or word in snippet:
            score += 5.0

    # Penalizza argomenti futili
    for word in LOW_PRIORITY:
        if word in title:
            score -= 5.0

    # Leggero premio per articoli con titoli descriptivi lunghi (spesso più approfonditi)
    score += min(len(title) / 20.0, 3.0)
    return score


def _fetch_single_feed(feed_url: str) -> List[Dict]:
    headers = {"User-Agent": "Mozilla/5.0"}
    items: List[Dict] = []
    try:
        r = requests.get(feed_url, headers=headers, timeout=6)
        if r.status_code != 200:
            return items
        
        root = ET.fromstring(r.content)
        # Prende i primi 10 articoli da ogni fonte per non sovraccaricare
        for item in root.findall(".//item")[:10]:
            title_text = item.findtext("title")
            title = (title_text or "").strip()
            link_text = item.findtext("link")
            link = (link_text or "").strip()
            desc_text = item.findtext("description")
            description = _clean_html(desc_text or "")

            if title and link:
                items.append({
                    "title": title,
                    "url": link,
                    "snippet": description[:250],
                    "source": feed_url,
                })
    except Exception as e:
        # Silently fail for individual feeds to avoid crashing the whole batch
        pass
    return items


def fetch_latest_news(topic: Optional[str] = None, limit: int = 5) -> List[Dict]:
    """
    Raccoglie news dalle fonti internazionali. 
    L'LLM deciderà il topic in base alla richiesta dell'utente.
    """
    topic_lower = (topic or "").lower()
    
    # NLP molto basico per capire quale dict di feed usare se il topic è specifico
    target_category = "geopolitics_world" # Default fallback
    feeds_to_fetch = []

    if any(k in topic_lower for k in ["tech", "ai", "scienz", "scopert", "spazio", "robot", "computer"]):
        target_category = "tech_science"
        feeds_to_fetch = RSS_FEEDS["tech_science"]
    elif any(k in topic_lower for k in ["econom", "mercati", "finanz", "borsa", "soldi", "business"]):
        target_category = "economics_business"
        feeds_to_fetch = RSS_FEEDS["economics_business"]
    elif any(k in topic_lower for k in ["mondo", "esteri", "guerra", "politic", "geopolitic"]):
        target_category = "geopolitics_world"
        feeds_to_fetch = RSS_FEEDS["geopolitics_world"]
    else:
        # Topic generico (es "dimmi le notizie di oggi") -> Mischia le top fonti mondiali di tutto
        target_category = "geopolitics_world"
        feeds_to_fetch = RSS_FEEDS["geopolitics_world"] + RSS_FEEDS["tech_science"][:3] + RSS_FEEDS["economics_business"][:2]

    # Scarica i feed in parallelo
    results: List[Dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(12, len(feeds_to_fetch))) as executor:
        for feed_items in executor.map(_fetch_single_feed, feeds_to_fetch):
            results.extend(feed_items)

    # Deduplicazione
    seen = set()
    deduped: List[Dict] = []
    for item in results:
        key = item["title"].lower()
        if key not in seen:
            seen.add(key)
            deduped.append(item)

    # Ranking in base alla pertinenza con la categoria calcolata
    deduped.sort(key=lambda x: _score_news(x, target_category), reverse=True)
    return deduped[:limit]


def format_news_for_voice(news_items: List[Dict]) -> List[str]:
    lines = []
    for item in news_items:
        title = item["title"]
        source = item["source"]

        # Trasforma gli URL disordinati nei nomi prestigiosi delle testate
        if "nytimes" in source: source = "The New York Times"
        elif "guardian" in source: source = "The Guardian"
        elif "reuters" in source: source = "Reuters"
        elif "cnbc" in source: source = "CNBC"
        elif "dj.com" in source or "wsj" in source: source = "The Wall Street Journal"
        elif "ft.com" in source: source = "Financial Times"
        elif "techcrunch" in source: source = "TechCrunch"
        elif "wired" in source: source = "Wired"
        elif "nature" in source: source = "Nature Magazine"
        elif "sciencedaily" in source: source = "Science Daily"
        elif "spectrum.ieee" in source: source = "IEEE Spectrum"
        elif "theverge" in source: source = "The Verge"
        elif "bbc" in source: source = "BBC News"
        elif "apnews" in source: source = "Associated Press"
        else: source = "Stampa Internazionale"

        lines.append(f"{title}. (Fonte: {source})")
    
    return lines