"""Repair words that PDF text extraction splits with a stray space ("dec lare", "o nly").

Each PDF splits different words, so without this a comparison between two editions
is full of changes that are not real. Two adjacent fragments are joined only when
the joined word is a known English word and at least one fragment is not.
"""
import re
from functools import lru_cache

from english_words import get_english_words_set

EXTRA = {"nraa", "ssr", "icfra", "issf", "competitor", "competitors", "sighters", "sighter", "spotting",
         "patched", "rimfire", "centrefire", "benchrest", "scrutineer", "scrutineers", "calibre", "calibres",
         "organisers", "organising", "programmed", "aggregates", "squadded", "squadding"}


@lru_cache(maxsize=1)
def vocab():
    return get_english_words_set(["web2", "gcide"], lower=True) | EXTRA


TOKEN = re.compile(r"\b([A-Za-z]+) ([A-Za-z]+)\b")
WORD = re.compile(r"[A-Za-z]+")


def word_counts(texts):
    """How often each word appears on its own in the source text."""
    counts = {}
    for t in texts:
        for w in WORD.findall(t):
            counts[w.lower()] = counts.get(w.lower(), 0) + 1
    return counts


def rejoin(text: str, counts: dict) -> str:
    """Join "dec lare" -> "declare" when the joined word is real and at least one
    fragment is not a word in its own right."""
    words = vocab()

    short_words = {"a", "i", "an", "to", "of", "in", "on", "or", "at", "by", "be", "is", "it", "as", "no",
                   "up", "so", "do", "go", "we", "he", "us", "if", "my", "me", "am", "x"}

    def real(w):
        """A fragment that is a word in its own right ("list", "or", "a")."""
        lw = w.lower()
        if len(lw) == 1:
            return lw in ("a", "i", "x")  # otherwise a stray letter is a fragment
        return lw in short_words or counts.get(lw, 0) >= 5 or (len(lw) >= 3 and lw in words)

    def should_join(a, b):
        joined = (a + b).lower()
        inflected = b.lower() in ("s", "es", "d", "ed") and a.lower() in words  # "involve s" -> "involves"
        if not (joined in words or counts.get(joined, 0) >= 1 or inflected):
            return False
        if real(a) and real(b):
            return False  # "in to", "a list", "defect or": two real words
        if a[0].isupper() and not b.islower():
            return False  # two capitalised words: names, headings
        if b.isupper() or (a.isupper() and len(a) > 1):
            return False  # acronyms and grade letters: "CRO use", "the ET", "a V-Bull"
        if a.isupper() and real(b):
            return False  # "B and C", "A list": a capital letter before a real word
        return True

    # walk the words left to right so that "must o nly" can still join "o nly"
    parts = re.split(r"(\s+)", text)
    out = []
    i = 0
    while i < len(parts):
        tok = parts[i]
        m = re.fullmatch(r"([A-Za-z]+)([^\sA-Za-z]*)", tok)  # word plus trailing punctuation
        if (m and len(out) >= 2 and out[-1] == " "
                and WORD.fullmatch(out[-2]) and should_join(out[-2], m.group(1))):
            out.pop()
            out[-1] = out[-1] + tok
        else:
            out.append(tok)
        i += 1
    return "".join(out)
