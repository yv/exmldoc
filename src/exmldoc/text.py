"""Text normalization and transliteration, using only the standard library.

EXML documents come from a corpus pipeline that used to transliterate
everything that would not survive an 8-bit encoding (quotes, dashes,
box-drawing characters in corpora such as TüBa-D/Z).  ``normalize_string``
folds the punctuation that has a plain ASCII equivalent, ``unidecode``
writes a string using only characters that a target encoding can
represent.  Both are cached because word forms repeat a lot.
"""
import unicodedata
from functools import lru_cache

#: punctuation that has a canonical ASCII spelling in our corpora
_TRANSLATION = str.maketrans(
    {
        **{c: '-' for c in "\u2010\u2012\u2013\u2014\u2015\u2212"},
        **{c: "'" for c in "\u2018\u2019\u201a\u2032\u02b9\u2039\u203a"},
        **{c: '"' for c in "\u201c\u201d\u201e\u2033\u02ba"},
        **{c: '*' for c in "\u2022\u2020\u2021"},
    }
)

#: characters that have no decomposition but a conventional ASCII stand-in
_APPROX = {
    "\u00b0": "deg",  # degree sign
    "\u00b1": "+-",  # plus-minus sign
    "\u00d7": "x",  # multiplication sign
    "\u00f7": "/",  # division sign
    "\u00a9": "(c)",
    "\u00ae": "(R)",
    "\u2122": "TM",
    "\u20ac": "EUR",
    "\u00a3": "GBP",
    "\u00a5": "JPY",
    "\u2026": "...",  # horizontal ellipsis
    "\u256f": "+",  # box/line drawing characters: corpora built from
    "\u253b": "+",  # old newspaper scans contain plenty of them
    "\u2501": "-",
    "\u25a1": "#",
}


@lru_cache(maxsize=200_000)
def normalize_string(s):
    """Fold dashes, curly quotes and bullets to their ASCII equivalent."""
    return s.translate(_TRANSLATION)


def unidecode(value, encoding="ascii"):
    """Return *value* written with characters that *encoding* can represent.

    Characters the target encoding cannot represent are decomposed (NFKD,
    accents dropped) into an equivalent, replaced by a look-alike from a
    short table, or dropped.  With ``encoding=None`` the value is returned
    unchanged.
    """
    if not value or encoding is None:
        return value
    try:
        value.encode(encoding)
    except UnicodeEncodeError:
        pass
    else:
        return value
    return "".join(
        ch if _encodable(ch, encoding) else _transliterate(ch, encoding)
        for ch in value
    )


@lru_cache(maxsize=None)
def _encodable(ch, encoding):
    try:
        ch.encode(encoding)
    except UnicodeEncodeError:
        return False
    return True


@lru_cache(maxsize=None)
def _transliterate(ch, encoding):
    """Best-effort replacement for a single character."""
    approx = _APPROX.get(ch)
    if approx is not None:
        return unidecode(approx, encoding)
    result = []
    for part in unicodedata.normalize("NFKD", ch):
        if part == ch or unicodedata.category(part) == "Mn":
            # no decomposition, or a combining mark (the accent is dropped)
            continue
        result.append(unidecode(part, encoding))
    return "".join(result)
