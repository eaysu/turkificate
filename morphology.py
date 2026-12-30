"""Small, deterministic helpers for Turkish suffix harmony.

The normalizer is deliberately not a general Turkish morphological analyser.
These helpers cover the productive suffixes that commonly follow numbers and
semiotic expressions (``5 TL'lik``, ``09:30'da`` and ``3 kg'dan``).
"""

from __future__ import annotations

import re

_VOWELS = "aeıioöuü"
_FRONT = "eiöü"
_ROUNDED = "ouöü"
_VOICELESS = "fstkçşhp"
# Numeral tails are the main callers here: ``üçü`` keeps ç, while ``dördü``
# and ``kitabı`` use the productive t/p/k changes.
_SOFTEN = {"p": "b", "t": "d", "k": "ğ"}
_HIGH_HARMONY = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}
_SUFFIX_FAMILY = {
    **dict.fromkeys(("inci", "ıncı", "uncu", "üncü", "nci", "ncı", "ncu", "ncü"), "ordinal"),
    **dict.fromkeys(("lik", "lık", "luk", "lük"), "derivation"),
    **dict.fromkeys(("de", "da", "te", "ta"), "locative"),
    **dict.fromkeys(("den", "dan", "ten", "tan"), "ablative"),
    **dict.fromkeys(("e", "a", "ye", "ya"), "dative"),
    **dict.fromkeys(("i", "ı", "u", "ü", "yi", "yı", "yu", "yü"), "accusative"),
    **dict.fromkeys(("in", "ın", "un", "ün", "nin", "nın", "nun", "nün"), "genitive"),
}
_TAIL_RE = re.compile(r"(\S+)$")
_TR_LETTERS_RE = re.compile(r"[a-zçğıöşüA-ZÇĞİÖŞÜ]+")


def _lower(text: str) -> str:
    if text.islower():
        return text
    if "I" in text or "İ" in text:
        text = text.replace("I", "ı").replace("İ", "i")
    return text.lower()


def _last_vowel(word: str) -> str:
    for char in reversed(_lower(word)):
        if char in _VOWELS:
            return char
    return "a"


def _low_vowel(word: str) -> str:
    return "e" if _last_vowel(word) in _FRONT else "a"


def _high_vowel(word: str) -> str:
    return _HIGH_HARMONY[_last_vowel(word)]


def _ends_vowel(word: str) -> bool:
    return bool(word) and _lower(word[-1]) in _VOWELS


def _softened(word: str) -> str:
    """Soften a final consonant before a vowel where the common rule applies."""
    if _lower(word) == "kırk":                                       # a numeral: kırkı, kırka (only dört softens: dördü)
        return word
    if word:
        last = _lower(word[-1])
        if last in _SOFTEN:
            return word[:-1] + _SOFTEN[last]
    return word


def _family(suffix: str) -> str | None:
    return _SUFFIX_FAMILY.get(_lower(suffix))


def _attach(phrase: str, suffix: str) -> str:
    """Any other suffix: glued to the last word, its vowels and d/t, c/ç re-harmonised to that word
    ("10'unda" -> 'onunda', "1990'larda" -> 'doksanlarda', "2000'li" -> 'binli', "4'ünde" -> 'dördünde').
    A number's suffix is written for how the number is read, so this mostly just drops the apostrophe;
    re-harmonising also covers a suffix written for an abbreviation ("TL'yle" -> 'lirayla')."""
    match = _TAIL_RE.search(phrase)
    if match is None or _TR_LETTERS_RE.fullmatch(suffix) is None:
        return f"{phrase}'{suffix}"
    prefix, tail = phrase[:match.start()], match.group(1)
    low_suffix = _lower(suffix)
    if low_suffix[0] in _VOWELS:
        tail = _softened(tail)
    tail_last = _lower(tail[-1])
    out, prev = [], _last_vowel(tail)
    for i, ch in enumerate(low_suffix):
        if ch in "ae":
            ch = "e" if prev in _FRONT else "a"
        elif ch in "ıiuü":
            ch = _HIGH_HARMONY[prev]
        elif i == 0 and ch in "dt":
            ch = "t" if tail_last in _VOICELESS else "d"
        elif i == 0 and ch in "cç":
            ch = "ç" if tail_last in _VOICELESS else "c"
        if ch in _VOWELS:
            prev = ch
        out.append(ch)
    return prefix + tail + "".join(out)


def inflect_tail(phrase: str, source_suffix: str | None) -> str:
    """Attach the equivalent productive suffix to the final word in *phrase*.

    Other suffixes are glued on with vowel harmony (``_attach``); a suffix that is not plain letters keeps its apostrophe.
    """
    if not source_suffix:
        return phrase
    family = _family(source_suffix)
    if family is None:
        return _attach(phrase, source_suffix)

    match = _TAIL_RE.search(phrase)
    if match is None:
        return phrase
    prefix, tail = phrase[:match.start()], match.group(1)
    vowel = _ends_vowel(tail)
    lv = _last_vowel(tail)
    low = "e" if lv in _FRONT else "a"
    high = _HIGH_HARMONY[lv]
    stop = "t" if _lower(tail[-1]) in _VOICELESS else "d"

    if family == "ordinal":
        addition = f"n{high}" if vowel else f"{high}nc{high}"
    elif family == "derivation":
        addition = f"l{high}k"
    elif family == "locative":
        addition = f"{stop}{low}"
    elif family == "ablative":
        addition = f"{stop}{low}n"
    elif family == "dative":
        tail = _softened(tail)
        addition = f"y{low}" if vowel else low
    elif family == "accusative":
        tail = _softened(tail)
        addition = f"y{high}" if vowel else high
    else:  # genitive
        tail = _softened(tail)
        addition = f"n{high}n" if vowel else f"{high}n"
    return prefix + tail + addition
