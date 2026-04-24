"""Scrape Bitcoin/crypto conference events from events.coinpedia.org.

Relevance scoring (weighted keyword match):
  +2: bitcoin, lightning, btc, satoshi, taproot
  +1: layer 2, mining, utxo, schnorr, mempool
  -1: ethereum, defi, nft, altcoin, web3

Higher scores = more Bitcoin-focused. Negative scores filtered as irrelevant.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

TARGET_URL = "https://events.coinpedia.org/"

POSITIVE_HIGH = ["bitcoin", "lightning", "btc", "satoshi", "taproot"]
POSITIVE_LOW = ["layer 2", "mining", "utxo", "schnorr", "mempool"]
NEGATIVE = ["ethereum", "defi", "nft", "altcoin", "web3"]


@dataclass
class ConferenceEvent:
    name: str
    date: str = ""
    location: str = ""
    website_url: str = ""
    description: str = ""
    relevance_score: float = 0.0


def _compute_relevance(text: str) -> float:
    text_lower = text.lower()
    score = 0.0
    for kw in POSITIVE_HIGH:
        if kw in text_lower:
            score += 2
    for kw in POSITIVE_LOW:
        if kw in text_lower:
            score += 1
    for kw in NEGATIVE:
        if kw in text_lower:
            score -= 1
    return score


def _parse_events(html: str) -> list[ConferenceEvent]:
    soup = BeautifulSoup(html, "lxml")
    events = []

    # Try multiple common patterns for event listing pages
    cards = (
        soup.find_all("article")
        or soup.find_all(class_=re.compile(r"event|card|listing", re.I))
        or soup.find_all("li", class_=re.compile(r"event|item", re.I))
    )

    if not cards:
        # Fallback: grab all heading+link pairs as candidate events
        cards = soup.find_all(["h2", "h3"])

    for card in cards:
        name = ""
        date = ""
        location = ""
        url = ""
        description = ""

        # Extract name
        heading = card.find(["h1", "h2", "h3", "h4"]) or card
        name = heading.get_text(strip=True)
        if not name or len(name) < 3:
            continue

        # Extract link
        link = card.find("a", href=True)
        if link:
            url = link.get("href", "")
            if url and not url.startswith("http"):
                url = "https://events.coinpedia.org" + url

        # Extract date — look for time tags or date-like text
        time_tag = card.find("time")
        if time_tag:
            date = time_tag.get_text(strip=True) or time_tag.get("datetime", "")
        else:
            date_match = re.search(
                r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}",
                card.get_text(),
                re.IGNORECASE,
            )
            if date_match:
                date = date_match.group()

        # Extract location
        loc_el = card.find(class_=re.compile(r"location|city|venue", re.I))
        if loc_el:
            location = loc_el.get_text(strip=True)

        # Extract description
        desc_el = card.find("p")
        if desc_el:
            description = desc_el.get_text(strip=True)[:300]

        score = _compute_relevance(f"{name} {description}")
        events.append(
            ConferenceEvent(
                name=name,
                date=date,
                location=location,
                website_url=url,
                description=description,
                relevance_score=score,
            )
        )

    return events


async def scrape_conferences(save_to_db: bool = True) -> list[ConferenceEvent]:
    """Scrape events.coinpedia.org and return list of ConferenceEvent objects."""
    logger.info(f"Scraping conferences from {TARGET_URL}")

    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        resp = await client.get(TARGET_URL, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        html = resp.text

    events = _parse_events(html)
    logger.info(f"Found {len(events)} events; scoring for Bitcoin relevance...")

    # Sort by relevance
    events.sort(key=lambda e: e.relevance_score, reverse=True)

    if save_to_db:
        from storage.database import get_session, init_db
        from storage.models import Conference

        init_db()
        with get_session() as session:
            for ev in events:
                conf = Conference(
                    name=ev.name,
                    date=ev.date,
                    location=ev.location,
                    website_url=ev.website_url,
                    relevance_score=ev.relevance_score,
                )
                session.add(conf)
            session.commit()
        logger.info(f"Saved {len(events)} conferences to DB")

    return events
