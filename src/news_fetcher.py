"""North American Macro, TSX & ETF Financial News Sentiment Engine."""

from __future__ import annotations

import json
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import requests
import yfinance as yf

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

POSITIVE_TERMS = {
    "rally": 0.9, "surge": 1.0, "surges": 1.0, "soar": 1.0, "record high": 1.1,
    "bullish": 1.0, "rate cut": 0.9, "cuts rates": 0.9, "easing": 0.7, "growth": 0.6,
    "strong": 0.6, "beat": 0.8, "beats": 0.8, "outperform": 0.8, "inflows": 0.8,
    "dividend": 0.5, "recovery": 0.7, "gain": 0.5, "gains": 0.5, "upgrade": 0.8,
    "soft landing": 0.9, "cooling inflation": 0.9, "rebound": 0.7, "optimism": 0.7,
}

NEGATIVE_TERMS = {
    "plunge": -1.1, "crash": -1.2, "selloff": -1.0, "sell-off": -1.0, "drop": -0.7,
    "falls": -0.6, "bearish": -1.0, "recession": -1.1, "tariff": -0.7, "tariffs": -0.7,
    "inflation": -0.5, "rate hike": -0.9, "downgrade": -0.9, "outflows": -0.8,
    "slump": -0.9, "warning": -0.8, "weak": -0.7, "decline": -0.6, "risk": -0.4,
    "volatility": -0.5, "deficit": -0.5, "unemployment": -0.7, "contraction": -0.9,
}


def score_text_sentiment(text: str) -> Dict[str, Any]:
    if not text:
        return {"score": 0.0, "label": "中性"}
    low = text.lower()
    total, hits = 0.0, 0
    for term, w in POSITIVE_TERMS.items():
        if term in low:
            total += w
            hits += 1
    for term, w in NEGATIVE_TERMS.items():
        if term in low:
            total += w
            hits += 1
    if hits == 0:
        return {"score": 0.0, "label": "中性"}
    score = max(-1.0, min(1.0, total / (1.5 + 0.5 * hits)))
    label = "利好" if score >= 0.16 else ("利空" if score <= -0.16 else "中性")
    return {"score": round(score, 3), "label": label}


def _parse_rss(url: str, source_name: str, limit: int = 18) -> List[Dict[str, Any]]:
    resp = requests.get(url, headers=HEADERS, timeout=8)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    out: List[Dict[str, Any]] = []
    for item in root.findall(".//item")[:limit]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        desc = re.sub(r"<[^>]+>", "", (item.findtext("description") or "")).strip()
        if not title:
            continue
        sent = score_text_sentiment(f"{title} {desc[:120]}")
        out.append({
            "symbol": "MACRO",
            "title": title,
            "summary": desc[:160],
            "source": source_name,
            "published_at": pub[:22] if pub else datetime.now().strftime("%Y-%m-%d %H:%M"),
            "url": link,
            "sentiment_score": sent["score"],
            "sentiment_label": sent["label"],
        })
    return out


def update_etf_news(etf_list: List[Dict[str, Any]], news_dir: Path) -> Dict[str, Any]:
    """Fetch TSX, S&P 500, Bank of Canada, and ETF-linked news & compute sentiment."""
    news_dir.mkdir(parents=True, exist_ok=True)
    all_news: List[Dict[str, Any]] = []
    seen = set()

    # 1. Fetch news from key benchmark proxies (SPY, XIU.TO, XEQT.TO, XBB.TO, EFA, EEM)
    proxy_map = [
        ("XEQT.TO", "XEQT.TO"),
        ("XIU.TO", "XIC.TO"),
        ("SPY", "XUS.TO"),
        ("EFA", "XEF.TO"),
        ("EEM", "XEC.TO"),
        ("TLT", "XBB.TO"),
    ]
    for yf_sym, tag_sym in proxy_map:
        try:
            raw_news = yf.Ticker(yf_sym).news or []
            count = 0
            for n in raw_news:
                content = n.get("content") if isinstance(n.get("content"), dict) else n
                title = (content.get("title") or n.get("title") or "").strip()
                if not title or title in seen:
                    continue
                seen.add(title)
                summary = (content.get("summary") or content.get("description") or "").strip()
                pub = content.get("pubDate") or ""
                if not pub and n.get("providerPublishTime"):
                    pub = datetime.fromtimestamp(n["providerPublishTime"]).strftime("%Y-%m-%d %H:%M")
                provider = (
                    (content.get("provider") or {}).get("displayName")
                    if isinstance(content.get("provider"), dict)
                    else n.get("publisher")
                ) or "Yahoo Finance"
                url = (
                    (content.get("canonicalUrl") or {}).get("url")
                    if isinstance(content.get("canonicalUrl"), dict)
                    else n.get("link")
                ) or f"https://finance.yahoo.com/quote/{yf_sym}"
                sent = score_text_sentiment(f"{title} {summary}")
                all_news.append({
                    "symbol": tag_sym,
                    "title": title,
                    "summary": summary[:160],
                    "source": provider,
                    "published_at": str(pub)[:19].replace("T", " "),
                    "url": url,
                    "sentiment_score": sent["score"],
                    "sentiment_label": sent["label"],
                })
                count += 1
                if count >= 4:
                    break
        except Exception as exc:
            logger.debug("News fetch failed for %s: %s", yf_sym, exc)

    # 2. Supplement with Canadian / TSX / ETF Google News RSS
    try:
        rss_url = "https://news.google.com/rss/search?q=TSX+OR+%22Bank+of+Canada%22+OR+%22S%26P+500%22+ETF&hl=en-CA&gl=CA&ceid=CA:en"
        for item in _parse_rss(rss_url, "Canada Market RSS", limit=12):
            if item["title"] not in seen:
                seen.add(item["title"])
                all_news.append(item)
    except Exception as exc:
        logger.debug("Canada RSS fetch failed: %s", exc)

    # Compute per-category / ticker sentiment
    ticker_sent: Dict[str, float] = {}
    grouped: Dict[str, List[float]] = {}
    for n in all_news:
        if n["symbol"] != "MACRO":
            grouped.setdefault(n["symbol"], []).append(float(n["sentiment_score"]))
    for sym, arr in grouped.items():
        ticker_sent[sym] = round(sum(arr) / len(arr), 4)

    macro_sent = round(sum(n["sentiment_score"] for n in all_news) / len(all_news), 4) if all_news else 0.0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today_str = datetime.now().strftime("%Y-%m-%d")

    (news_dir / "etf_macro_news.json").write_text(
        json.dumps({"updated_at": now_str, "macro_sentiment": macro_sent, "items": all_news}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if all_news:
        pd.DataFrame(all_news).to_csv(news_dir / f"news_log_{today_str}.csv", index=False)

    return {
        "updated_at": now_str,
        "macro_sentiment": macro_sent,
        "ticker_sentiment": ticker_sent,
        "news": all_news,
    }
