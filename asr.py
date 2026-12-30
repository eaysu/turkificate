"""ASR mode: the reverse of turkificate. Spoken Turkish, as a speech recognizer writes it, becomes written text.

>>> from turkificate import asr
>>> asr("bin dört yüz doksan dokuz virgül elli liralık işlem")
'1499,50 liralık işlem'
>>> asr("akışlı model bir virgül yirmi sekiz saniye ile çalışıyor")
'Akışlı model 1,28 saniye ile çalışıyor'

Steps:
1. Inverse text normalization (``itn.py``, from the balbal package, Apache-2.0): numbers, dates, phone numbers,
   percentages, times, e-mail addresses, acronyms ('yüzde on beş' -> '%15', 'saat dokuz kırk beşte' -> "9 45'te").
2. Display fixes (``itn_tidy.py``): decimals ('bir virgül yirmi sekiz' -> '1,28'), clock times ('saat 18.10'),
   millions ('33 milyon').
3. Casing (optional): known proper nouns get their capitals and the text starts with a capital letter.

Punctuation is not added: that needs a punctuation model.
"""

import re

from .itn import itn_digits, itn_text
from .itn_names import OTHER, PERSON
from .itn_tidy import tidy

__all__ = ["asr", "inverse_normalize", "asr_digits"]

_NAMES = {n.replace("İ", "i").replace("I", "ı").lower(): n for n in PERSON + OTHER}


def _upper_first(w: str) -> str:
    return (w[0].replace("i", "İ").replace("ı", "I").upper() + w[1:]) if w else w


def _case(tok: str) -> str:
    """A known name gets its written capitals; trailing punctuation and an apostrophe suffix are kept ("ankara'da" -> "Ankara'da")."""
    m = re.match(r"^(.*?)([.,;:!?]*)$", tok)
    word, punct = m.group(1), m.group(2)
    base, sep, rest = word.partition("'")
    key = base.replace("İ", "i").replace("I", "ı").lower()
    name = _NAMES.get(key if base == key else base)
    return name + sep + rest + punct if name else tok


def asr(text: str, *, case: bool = True) -> str:
    """Spoken Turkish -> written Turkish (numbers as digits; with ``case``, names capitalised and a capital first letter)."""
    text = (text or "").strip()
    if not text:
        return text
    out = tidy(itn_text(text), text)
    if not case:
        return out
    out = re.sub(r"[^\s]+", lambda m: _case(m.group(0)), out)
    first = out.split(" ", 1)[0]
    if first[:1].islower() and any(ch.isupper() for ch in first):  # iPhone, e-Devlet stay as written
        return out
    if "@" in first or "://" in first or first.startswith("www."):  # an address keeps its lowercase
        return out
    return _upper_first(out)


inverse_normalize = asr


def asr_digits(text: str) -> str:
    """Scoring form for lowercase, unpunctuated text: every number spelled digit by digit
    ('doksan yüz yirmi üç' == 'dokuz sıfır bir iki üç' -> '9 0 1 2 3'), so reading and grouping differences do not count as errors."""
    return itn_digits(text)
