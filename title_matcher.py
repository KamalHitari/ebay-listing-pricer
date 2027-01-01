"""Title matcher for supplier price lists (Al Arqam style).

Input: a supplier price list as plain text (for example an email body), one
product per line, with a USD price written as "$12.34". Barcodes are optional.

For each buyer title we return candidate supplier matches with a confidence
percentage:
  * a barcode match is always 100%;
  * otherwise the score is a similarity between the normalised titles, after
    platform prefixes such as NS and NS2 are stripped.

Only candidates at or above MIN_SCORE (60%) are returned. Matches below
REVIEW_BELOW (85%) are flagged for manual review.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import Iterable, List, Optional

MIN_SCORE = 60.0
REVIEW_BELOW = 85.0

# Platform prefixes stripped from the start of a title before comparing.
PLATFORM_PREFIXES = {"ns", "ns2", "ps4", "ps5", "xbox", "xb1", "xbsx", "pc"}

_PRICE_RE = re.compile(r"\$\s*(\d+(?:\.\d{1,2})?)")
_BARCODE_RE = re.compile(r"\b(\d{12,13})\b")


@dataclass(frozen=True)
class Product:
    title: str
    price_usd: Optional[float] = None
    barcode: Optional[str] = None


@dataclass(frozen=True)
class Candidate:
    product: Product
    score: float
    method: str  # "barcode" or "title"

    @property
    def needs_review(self) -> bool:
        return self.method != "barcode" and self.score < REVIEW_BELOW


def normalise(title: str) -> str:
    """Lower-case, drop punctuation, and strip leading platform prefixes."""
    text = title.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    tokens = text.split()
    while tokens and tokens[0] in PLATFORM_PREFIXES:
        tokens.pop(0)
    return " ".join(tokens)


def similarity(a: str, b: str) -> float:
    """Similarity of two titles in percent (0-100)."""
    na, nb = normalise(a), normalise(b)
    if not na or not nb:
        return 0.0
    seq = difflib.SequenceMatcher(None, na, nb).ratio()
    # Token-sorted comparison makes word order differences cheap.
    tok = difflib.SequenceMatcher(
        None, " ".join(sorted(na.split())), " ".join(sorted(nb.split()))
    ).ratio()
    return round(max(seq, tok) * 100, 1)


def parse_price_list(text: str) -> List[Product]:
    """Parse lines of the form 'Title ... $12.34' (optional 12-13 digit barcode)."""
    products: List[Product] = []
    for raw in text.splitlines():
        line = raw.strip()
        price_match = _PRICE_RE.search(line)
        if not price_match:
            continue
        barcode_match = _BARCODE_RE.search(line)
        title = line[: price_match.start()]
        if barcode_match:
            title = title.replace(barcode_match.group(1), " ")
        title = re.sub(r"[\s\-–|:,]+$", "", title).strip()
        if not title:
            continue
        products.append(
            Product(
                title=title,
                price_usd=float(price_match.group(1)),
                barcode=barcode_match.group(1) if barcode_match else None,
            )
        )
    return products


def match_title(
    buyer_title: str,
    catalogue: Iterable[Product],
    buyer_barcode: Optional[str] = None,
    min_score: float = MIN_SCORE,
) -> List[Candidate]:
    """Return supplier candidates for one buyer title, best first."""
    candidates: List[Candidate] = []
    for product in catalogue:
        if buyer_barcode and product.barcode and buyer_barcode == product.barcode:
            candidates.append(Candidate(product, 100.0, "barcode"))
            continue
        score = similarity(buyer_title, product.title)
        if score >= min_score:
            candidates.append(Candidate(product, score, "title"))
    candidates.sort(key=lambda c: c.score, reverse=True)
    return candidates
