"""ASR mode: the reverse of turkificate. Spoken Turkish, as a speech recognizer writes it, becomes written text.

>>> from turkificate import asr
>>> asr("bin dört yüz doksan dokuz virgül elli liralık işlem")
'1499,50 liralık işlem'
>>> asr("akışlı model bir virgül yirmi sekiz saniye ile çalışıyor")
'Akışlı model 1,28 saniye ile çalışıyor'

Steps:
1. Brand and technology names read back from their Turkish spelling, the reverse of turkificate's lexicons
   ('vatsaptan' -> "WhatsApp'tan", 'yu es bi' -> 'USB', 'beş ge' -> '5G'). A reading that is also an everyday word stays
   ('boş' is not Bosch, 'git' is not Git).
2. Inverse text normalization (``itn.py``, from the balbal package, Apache-2.0): numbers, dates, phone numbers,
   percentages, times, e-mail addresses, acronyms ('yüzde on beş' -> '%15', 'saat dokuz kırk beşte' -> "9 45'te").
3. Written conventions (``itn_tidy.py``): decimals ('1,28'), clock times ('saat 18.10'), millions and billions ('2,5 milyar'),
   ranges ('10-15'), fractions ('3/4'), arithmetic ('5 + 3 = 8'), negatives ('-5 derece'), ordinals from 10 up ('20. yüzyıl'),
   suffixed percentages ("%3'lük"), IBANs ('TR33 0006 ...'), web addresses ('google.com').
4. Casing (optional): known proper nouns get their capitals and the text starts with a capital letter.

Punctuation is not added: that needs a punctuation model.
"""

import re

from .data import COMPANIES, TECHNOLOGY_TERMS
from .itn import _proper_suffixes, itn_digits, itn_text
from .itn_names import OTHER, PERSON
from .itn_tidy import asr_rules, protect, restore, tidy

__all__ = ["asr", "inverse_normalize", "asr_digits"]

_NAMES = {n.replace("İ", "i").replace("I", "ı").lower(): n for n in PERSON + OTHER}

# ---- brand / technology names, read back --------------------------------------------------------------------------------------------
# readings that are everyday Turkish words (or read the same as written, so nothing to undo) are never reversed
_EVERYDAY = {"boş", "ruj", "ram", "pas", "sop", "pos", "rest", "meta", "gan", "sam", "rom", "del", "klip", "stim", "sas", "vev", "git",
             "glu", "o ot", "mo i", "yahu", "bi ay", "ay map", "ay pi", "em el", "ar el", "ey i", "ziro", "blü", "eay", "pop üç", "ayas", "meteor", "bört", "rag"}
_CASED = {"whatsapp": "WhatsApp", "youtube": "YouTube", "linkedin": "LinkedIn", "paypal": "PayPal", "tiktok": "TikTok",
          "playstation": "PlayStation", "github": "GitHub", "openai": "OpenAI", "mcdonalds": "McDonald's", "fedex": "FedEx",
          "ebay": "eBay", "hp": "HP", "ibm": "IBM", "xbox": "Xbox", "garanti bbva": "Garanti BBVA", "media markt": "MediaMarkt",
          "burger king": "Burger King", "coca cola": "Coca-Cola", "airbnb": "Airbnb", "gmail": "Gmail"}


def _written(key):
    return _CASED.get(key) or (key if key != key.lower() else " ".join(w.capitalize() for w in key.split()))


_BRANDS = {}
for _lex in (COMPANIES, TECHNOLOGY_TERMS):
    for _w, _spoken in _lex.items():
        _sp = _spoken.lower()
        if _sp in _EVERYDAY or _sp == _w.lower():
            continue
        _BRANDS[_sp] = _written(_w)
_BRAND_RE = re.compile(r"(?<![\w'])(" + "|".join(re.escape(k) for k in sorted(_BRANDS, key=len, reverse=True)) + r")([a-zçğıöşü]*)(?![\w'])")


def _brand(m):
    spoken, suf = m[1], m[2]
    if suf and suf not in _proper_suffixes(spoken.split()[-1]) and suf not in ("lar", "ler", "ı", "i", "u", "ü"):
        return m[0]
    return _BRANDS[spoken] + ("'" + suf if suf else "")


# ---- web addresses ------------------------------------------------------------------------------------------------------------------
_TLD = r"(?:com|net|org|edu|gov|tr|io|ai|info|biz|co|uk|de)"
_HOST = re.compile(r"(?<![\w@.])((?:(?:WWW|ve ve ve|dabıl yu dabıl yu dabıl yu) nokta )?(?:[\wçğıöşüÇĞİÖŞÜ'-]+ nokta )+" + _TLD +
                   r"(?: nokta " + _TLD + r")*)((?: bölü [\w-]+)*)(?![\w])", re.I)


def _host(m):
    host = m[1]
    host = re.sub(r"^(?:WWW|ve ve ve|dabıl yu dabıl yu dabıl yu) nokta ", "www.", host, flags=re.I)
    host = host.replace(" nokta ", ".").replace("'", "").lower()
    return host + m[2].replace(" bölü ", "/").lower()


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
    spoken = protect(_BRAND_RE.sub(_brand, text))
    out = restore(asr_rules(tidy(itn_text(spoken), spoken), itn_text))
    out = _HOST.sub(_host, out)
    out = re.sub(r"\S*@\S+", lambda m: m[0].lower(), out)                  # e-mail addresses are lowercase ('Gmail' inside one too)
    if not case:
        return out
    out = re.sub(r"[^\s]+", lambda m: _case(m.group(0)), out)
    first = out.split(" ", 1)[0]
    if first[:1].islower() and any(ch.isupper() for ch in first):  # iPhone, e-Devlet stay as written
        return out
    if "@" in first or "://" in first or first.startswith("www.") or re.match(r"[\w-]+\." + _TLD + r"\b", first):
        return out
    return _upper_first(out)


inverse_normalize = asr


def asr_digits(text: str) -> str:
    """Scoring form for lowercase, unpunctuated text: every number spelled digit by digit
    ('doksan yüz yirmi üç' == 'dokuz sıfır bir iki üç' -> '9 0 1 2 3'), so reading and grouping differences do not count as errors."""
    return itn_digits(text)
