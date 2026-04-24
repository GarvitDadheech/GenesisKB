"""Fetch ground-truth transcripts from bitcointranscripts GitHub repo.

Uses the GitHub API to list all .md files in the repo tree, then fuzzy-matches
the video title against filenames using rapidfuzz with a threshold of 75.
Strips YAML frontmatter and caches results in the ReferenceTranscript table.
"""

import logging
import os
import re
from typing import Optional

import httpx
from rapidfuzz import fuzz

logger = logging.getLogger(__name__)

GITHUB_TREE_URL = (
    "https://api.github.com/repos/bitcointranscripts/bitcointranscripts/"
    "git/trees/master?recursive=1"
)
RAW_BASE_URL = (
    "https://raw.githubusercontent.com/bitcointranscripts/bitcointranscripts/master/"
)
MATCH_THRESHOLD = 75


def _strip_frontmatter(text: str) -> str:
    """Remove YAML frontmatter delimited by --- at top of file."""
    pattern = r"^\s*---\s*\n.*?\n---\s*\n"
    stripped = re.sub(pattern, "", text, count=1, flags=re.DOTALL)
    return stripped.strip()


def _fetch_tree(token: Optional[str] = None) -> list[dict]:
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with httpx.Client(timeout=30) as client:
        resp = client.get(GITHUB_TREE_URL, headers=headers)
        resp.raise_for_status()
        data = resp.json()
    return [item for item in data.get("tree", []) if item["path"].endswith(".md")]


def _best_match(title: str, md_files: list[dict]) -> Optional[dict]:
    """Find the best-matching .md file for a given video title."""
    best_score = 0
    best_file = None
    title_clean = title.lower()
    for item in md_files:
        filename = os.path.splitext(os.path.basename(item["path"]))[0]
        filename_clean = filename.replace("-", " ").replace("_", " ").lower()
        score = fuzz.token_sort_ratio(title_clean, filename_clean)
        if score > best_score:
            best_score = score
            best_file = item
    if best_score >= MATCH_THRESHOLD:
        logger.info(
            f"Reference match: '{best_file['path']}' (score={best_score}) for title='{title}'"
        )
        return best_file
    logger.info(f"no reference transcript found for: {title} (best score={best_score})")
    return None


def _fetch_raw(path: str, token: Optional[str] = None) -> str:
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = RAW_BASE_URL + path
    with httpx.Client(timeout=30) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
    return resp.text


def fetch_reference(
    video_id: str,
    title: str,
    session,
    github_token: Optional[str] = None,
) -> Optional[str]:
    """
    Fetch ground-truth reference transcript for a video.
    Checks DB cache first, then fetches from GitHub if not found.
    Returns cleaned text or None if no match found.
    """
    from sqlmodel import select
    from storage.models import ReferenceTranscript

    cached = session.exec(
        select(ReferenceTranscript).where(ReferenceTranscript.video_id == video_id)
    ).first()
    if cached:
        logger.info(f"Reference transcript loaded from cache for {video_id}")
        return cached.text

    token = github_token or os.getenv("GITHUB_TOKEN")
    try:
        md_files = _fetch_tree(token)
        best = _best_match(title, md_files)
        if best is None:
            return None

        raw_content = _fetch_raw(best["path"], token)
        clean_text = _strip_frontmatter(raw_content)

        source_url = f"https://github.com/bitcointranscripts/bitcointranscripts/blob/master/{best['path']}"
        ref = ReferenceTranscript(
            video_id=video_id,
            source_url=source_url,
            text=clean_text,
        )
        session.add(ref)
        session.commit()
        logger.info(f"Cached reference transcript for {video_id} from {source_url}")
        return clean_text

    except Exception as e:
        logger.error(f"Error fetching reference transcript for '{title}': {e}")
        return None
