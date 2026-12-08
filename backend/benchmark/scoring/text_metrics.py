"""Benchmark-owned metrics (not from an upstream scorer). Frozen with the rest of benchmark/.

normalize()        NFKC, lowercase, whitespace collapsed. Used everywhere below.
page_ned()         Levenshtein distance / max(len) on normalized text. 0 = identical, 1 = nothing shared.
word_f1()          F1 over the multiset of \\w+ tokens (order-free, so legitimate reading-order
                   differences on multi-column pages are not double-penalized; page_ned covers order).
contains_answer()  every required answer string appears in the text as whole words (so "5" is not found
                   in "15"); lists need all items, otherwise any one of `answers`. answers_variants are
                   not used, matching the official DUDE scorer.
"""
import re
import unicodedata
from collections import Counter

from rapidfuzz.distance import Levenshtein

_WORD = re.compile(r"\w+")


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text or "").lower().split())


def page_ned(gold: str, pred: str) -> float:
    g, p = normalize(gold), normalize(pred)
    if not g and not p:
        return 0.0
    return Levenshtein.distance(g, p) / max(len(g), len(p))


def word_f1(gold: str, pred: str) -> float:
    g, p = Counter(_WORD.findall(normalize(gold))), Counter(_WORD.findall(normalize(pred)))
    if not g and not p:
        return 1.0
    overlap = sum((g & p).values())
    if not overlap:
        return 0.0
    precision, recall = overlap / sum(p.values()), overlap / sum(g.values())
    return 2 * precision * recall / (precision + recall)


def contains_answer(answer_type: str, answers: list, text: str) -> bool:
    hay = normalize(text)
    needles = [normalize(a) for a in answers if normalize(a)]
    if not needles:
        return False
    found = [re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", hay) is not None for n in needles]
    return all(found) if "list" in answer_type else any(found)
