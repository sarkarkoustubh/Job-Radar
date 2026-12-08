"""Pick the verbatim evidence quote for a criterion from an extracted post."""

from __future__ import annotations

from app.schemas import ExtractedPost

def pick_evidence_quote(post: ExtractedPost, primary_key: str, *fallback_keys: str) -> str:
    quotes = post.evidence_quotes or {}
    for k in (primary_key, *fallback_keys, "degree"):
        val = (quotes.get(k) or "").strip()
        if val:
            return val
    if post.raw_eligibility_text:
        for ln in post.raw_eligibility_text.splitlines():
            if ln.strip():
                return ln.strip()
    return f"Post: {post.post_title}"
