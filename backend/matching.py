"""Metadata-only matching for explicit Spotify track candidates."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json

def normalize(value: str) -> str:
    value = value.casefold()
    value = re.sub(r"\\([^)]*\\)|\\[[^]]*\\]", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())

def similarity(left: str, right: str) -> float:
    a, b = normalize(left), normalize(right)
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()

def score_candidate(source: dict[str, Any], candidate: dict[str, Any]) -> float:
    title_score = similarity(source.get("name", ""), candidate.get("name", ""))
    source_artists = [a.get("name", "") for a in source.get("artists", [])]
    candidate_artists = [a.get("name", "") for a in candidate.get("artists", [])]
    if not source_artists or not candidate_artists:
        artist_score = 0.0
    else:
        artist_score = max(
            similarity(a, b) for a in source_artists for b in candidate_artists
        )
    source_ms = int(source.get("duration_ms") or 0)
    candidate_ms = int(candidate.get("duration_ms") or 0)
    duration_score = 0.0
    if source_ms and candidate_ms:
        duration_score = max(0.0, 1.0 - abs(source_ms - candidate_ms) / max(source_ms, candidate_ms))
    return round(title_score * 0.60 + artist_score * 0.30 + duration_score * 0.10, 4)

def find_explicit_candidates(source: dict[str, Any], access_token: str,
                             limit: int = 20) -> list[dict[str, Any]]:
    artists = " ".join(a.get("name", "") for a in source.get("artists", []))
    query = f'track:"{source.get("name", "")}" artist:"{artists}"'
    url = "https://api.spotify.com/v1/search?" + urlencode({
        "q": query, "type": "track", "limit": min(max(limit, 1), 50)
    })
    request = Request(url, headers={"Authorization": f"Bearer {access_token}"})
    with urlopen(request, timeout=20) as response:
        payload = json.loads(response.read())
    tracks = payload.get("tracks", {}).get("items", [])
    results = []
    source_id = source.get("id")
    for candidate in tracks:
        if not candidate.get("explicit") or candidate.get("id") == source_id:
            continue
        score = score_candidate(source, candidate)
        if score < 0.72:
            continue
        results.append({
            "name": candidate.get("name", ""),
            "artists": ", ".join(a.get("name", "") for a in candidate.get("artists", [])),
            "album": (candidate.get("album") or {}).get("name", ""),
            "duration_ms": candidate.get("duration_ms", 0),
            "score": score,
            "url": (candidate.get("external_urls") or {}).get("spotify", ""),
            "id": candidate.get("id", ""),
        })
    return sorted(results, key=lambda item: item["score"], reverse=True)
