"""Deterministic contextual retrieval for routed evidence."""
import re
import unicodedata
from collections import Counter
from typing import Any, Dict, List


def _names(items: Any) -> List[str]:
    return [str(item.get("name") or "").strip() for item in items or [] if isinstance(item, dict) and str(item.get("name") or "").strip()]


def _values(items: Any) -> List[str]:
    return [str(item.get("value") or "").strip() for item in items or [] if isinstance(item, dict) and str(item.get("value") or "").strip()]


def ranking_query_parts(assertion: Dict[str, Any]) -> Dict[str, List[str]]:
    context = assertion.get("context") or {}
    hints = assertion.get("search_hints") or {}
    return {
        "text": [str(assertion.get("text") or "").strip()],
        "keywords": [str(item).strip() for item in hints.get("search_keywords") or [] if str(item).strip()],
        "suggested_queries": [str(item).strip() for item in hints.get("suggested_queries") or [] if str(item).strip()],
        "entities": _names(context.get("entities")),
        "locations": _names(context.get("locations")),
        "temporal": _values(context.get("temporal_context")),
    }


def words(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return {w for w in re.findall(r"[^\W_]+", folded) if len(w) > 2 and w != "unknown"}


def retrieval_terms(assertion, original_text=""):
    claim = assertion.get("text", "")
    parts = ranking_query_parts(assertion)
    context = assertion.get("context") or {}
    weights = Counter()
    phrases = []
    for group, field in (("entities", "name"), ("locations", "name"), ("temporal_context", "value")):
        for item in context.get(group, []):
            phrase = item.get(field, "")
            phrases.append(phrase)
            for word in words(phrase):
                weights[word] = max(weights[word], 1 + item.get("confidence", 0))
    phrases.extend(parts["suggested_queries"])
    phrases.extend(parts["keywords"])
    claim_words = words(claim)
    for word in claim_words:
        weights[word] += 1
    # Use one aligned passage. Overlap in both directions penalizes unrelated text.
    passages = [p for p in re.split(r"(?<=[.!?])\s+|\n+", original_text) if p.strip()]
    def alignment(passage):
        tokens = words(passage)
        return len(tokens & claim_words) / max(1, len(tokens | claim_words))
    if passages:
        passage = max(passages, key=alignment)
        if alignment(passage) >= 0.25:
            extras = [w for w in re.findall(r"\b\w+\b", passage) if words(w) - claim_words]
            phrases.extend(extras)
            for token in extras:
                weights.update(words(token))
    phrases.append(claim)
    candidates = {}
    for phrase in phrases:
        phrase = " ".join(phrase.split()[:16])[:160]
        tokens = words(phrase)
        if tokens:
            candidates.setdefault(frozenset(tokens), phrase)
    selected = []
    seen = set()
    while candidates and len(selected) < 6:
        def score(tokens):
            return sum(weights[t] + 1 for t in tokens - seen) / len(tokens) ** 0.65
        best = max(candidates, key=lambda tokens: (score(tokens), candidates[tokens].casefold()))
        if not best - seen:
            break
        selected.append(candidates.pop(best))
        seen.update(best)
    return selected


def contextual_queries(terms):
    terms = [term.strip() for term in terms if term.strip()]
    if not terms:
        return []
    first = " ".join(terms[:2])
    if len(terms) <= 2:
        return [first]
    alternatives = " ".join(terms[2:4] + terms[:1])
    return list(dict.fromkeys([first, alternatives]))


def candidate_text(item):
    return " ".join(str(item.get(k) or "") for k in ("title", "url", "snippet", "content"))


def relevance(target, text):
    return len(target & words(text)) / len(target) if target else 0
