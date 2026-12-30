"""Concrete normalizers (Strategy implementations).

Ordering note: concepts that contain numbers (percent, currency, dates, times,
ordinals, units) run BEFORE the bare ``numbers`` normalizer and already convert
their own digits, so no double conversion happens.
Email/URL normalizers run first so the symbol normalizer never sees raw @ or dots.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import date
from functools import lru_cache

from .base import Normalizer, register
from .data import (
    ABBREVIATIONS,
    COMPANIES,
    CURRENCY,
    MONTHS,
    SYMBOLS,
    TECHNOLOGY_TERMS,
    UNITS,
)
from .morphology import inflect_tail
from .numbers import integer_to_ordinal, integer_to_words, read_number

_TRAIL_PUNCT = re.compile(r'[.,;:!?)]+$')
_MULTI_SPACE = re.compile(r' +')
_WS_RE = re.compile(r'\s+')
_WORD_RE = re.compile(r'\w+')
_NON_DIGIT_RE = re.compile(r'\D')
_HAS_DIGIT = re.compile(r'\d')
_HAS_3_DIGITS = re.compile(r'\d{3}')
_HAS_4_DIGITS = re.compile(r'\d{4}')
_HAS_TC_CAND = re.compile(r'[1-9](?:[\s.-]?\d){10}')
_IBAN_SHAPE_RE = re.compile(r'TR\d{24}')
_PROTECTED_DATE_RE = re.compile(
    r'(?<!\d)(?:\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{4}-\d{2}-\d{2})(?!\d)'
)
_DIGIT_WORDS = [integer_to_words(i) for i in range(10)]
_TURKISH_LETTERS = {
    "A": "a", "B": "be", "C": "ce", "Ç": "çe", "D": "de", "E": "e",
    "F": "fe", "G": "ge", "Ğ": "yumuşak ge", "H": "he", "I": "ı",
    "İ": "i", "J": "je", "K": "ke", "L": "le", "M": "me", "N": "ne",
    "O": "o", "Ö": "ö", "P": "pe", "R": "re", "S": "se", "Ş": "şe",
    "T": "te", "U": "u", "Ü": "ü", "V": "ve", "Y": "ye", "Z": "ze",
}
_ROMAN_UPPER = frozenset("IVXLCDM")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
_ROMAN_RENDER_TABLE = (
    (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
    (90, "XC"), (50, "L"), (40, "XL"), (10, "X"),
    (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
)
_MINOR_CURRENCY_WORDS = {"lira": "kuruş", "dolar": "sent", "avro": "sent", "sterlin": "peni"}


def _trie_pattern(words: Iterable[str], *, space_as_ws: bool = False) -> str:
    """Compile a collection of literal keys into an equivalent greedy trie regex."""
    root: dict = {}
    for word in words:
        node = root
        for ch in word:
            node = node.setdefault(ch, {})
        node[""] = True

    def emit(node: dict) -> str:
        is_end = "" in node
        children = [(k, v) for k, v in node.items() if k != ""]
        if not children:
            return ""
        alts: list[str] = []
        single_chars: list[str] = []
        for ch, sub in sorted(children):
            esc = r"\s+" if (space_as_ws and ch == " ") else re.escape(ch)
            sub_pat = emit(sub)
            if not sub_pat and not (space_as_ws and ch == " "):
                single_chars.append(ch)
            else:
                alts.append(esc + sub_pat)
        if len(single_chars) > 1:
            alts.append("[" + "".join(re.escape(c) for c in single_chars) + "]")
        elif len(single_chars) == 1:
            alts.append(re.escape(single_chars[0]))
        if len(alts) == 1:
            body = alts[0]
            if is_end:
                if (
                    len(body) == 1
                    or (body.startswith("[") and body.endswith("]") and body.count("[") == 1)
                    or (body.startswith("\\") and len(body) == 2)
                ):
                    return body + "?"
                return "(?:" + body + ")?"
            return body
        joined = "|".join(alts)
        return ("(?:" + joined + ")?") if is_end else ("(?:" + joined + ")")

    return emit(root)


def _find_protected_dates(text: str) -> list[tuple[int, int]]:
    """Return sorted, non-overlapping spans of date-shaped expressions in *text*."""
    if len(text) < 8 or ("." not in text and "/" not in text and "-" not in text):
        return []
    return [match.span() for match in _PROTECTED_DATE_RE.finditer(text)]


@register
class EmailNormalizer(Normalizer):
    """Convert email addresses to spoken form: info@firma.com -> info et firma nokta com."""

    name = "emails"
    _requires_digit = False
    _may_add_digits = False

    def configure(self, **options):
        self._re = re.compile(r'[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+')

    def apply(self, text):
        if "@" not in text or "." not in text:
            return text

        def repl(m):
            local, domain = m.group(0).split('@', 1)
            local = (local
                     .replace('.', ' nokta ')
                     .replace('+', ' artı ')
                     .replace('-', ' tire ')
                     .replace('_', ' alt çizgi '))
            domain = domain.replace('.', ' nokta ').replace('-', ' tire ')
            return _MULTI_SPACE.sub(' ', f"{local.strip()} et {domain.strip()}")
        return self._re.sub(repl, text)


@register
class UrlNormalizer(Normalizer):
    """Convert URLs to spoken form: https://firma.com/detay -> firma nokta com bölü detay."""

    name = "urls"
    _requires_digit = False
    _may_add_digits = False

    def configure(self, **options):
        self._re = re.compile(r'https?://\S+|www\.\S+')

    def apply(self, text):
        if "://" not in text and "www." not in text:
            return text

        def repl(m):
            url = m.group(0)
            trail_m = _TRAIL_PUNCT.search(url)
            trail = trail_m.group(0) if trail_m else ''
            if trail:
                url = url[:-len(trail)]
            for prefix in ('https://', 'http://'):
                if url.startswith(prefix):
                    url = url[len(prefix):]
                    break
            www = url.lower().startswith('www.')                       # read, not dropped (was dropped, or read as 'www')
            if www:
                url = url[4:]
            url = (url
                   .replace('.', ' nokta ')
                   .replace('/', ' bölü ')
                   .replace('-', ' tire ')
                   .replace('_', ' alt çizgi '))
            spoken = _MULTI_SPACE.sub(' ', url).strip()
            return ('dabıl yu dabıl yu dabıl yu nokta ' if www else '') + spoken + trail
        return self._re.sub(repl, text)


@register
class CustomLexiconNormalizer(Normalizer):
    """Apply caller-owned pronunciations before built-in lexical concepts.

    Entries are matched case-insensitively as complete words or phrases. They
    intentionally take precedence over the bundled company and technology
    dictionaries, so an application can correct a brand pronunciation without
    forking the package.
    """

    name = "custom_lexicon"
    _requires_digit = False

    def configure(self, entries=None, **options):
        if entries is None:
            entries = {}
        if not isinstance(entries, Mapping):
            raise TypeError("custom_lexicon entries must be a mapping of source to spoken text")
        if not all(isinstance(source, str) and source and isinstance(spoken, str)
                   for source, spoken in entries.items()):
            raise ValueError("custom_lexicon entries must contain non-empty string keys and string values")
        self._entries = {source.casefold(): spoken for source, spoken in entries.items()}
        self._may_add_digits = any(_HAS_DIGIT.search(v) for v in self._entries.values())
        keys = sorted(entries, key=len, reverse=True)
        self._re = (
            re.compile(r"(?<!\w)(" + "|".join(re.escape(key) for key in keys) + r")(?!\w)", re.IGNORECASE)
            if keys else None
        )

    def apply(self, text):
        if self._re is None:
            return text
        return self._re.sub(lambda m: self._entries[m.group(1).casefold()], text)


def _digits_only(value):
    return _NON_DIGIT_RE.sub("", value)


def _read_digits(value):
    return " ".join(_DIGIT_WORDS[int(ch)] for ch in value)


def _normalize_phone_digits(value):
    digits = _digits_only(value)
    if digits.startswith("0090"):
        digits = digits[4:]
    if digits.startswith("90") and len(digits) == 12:
        digits = digits[2:]
    if digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "2345":
        return None
    return digits


def _read_phone_number(value):
    digits = _normalize_phone_digits(value)
    if digits is None:
        return None
    area, first, second, third = digits[:3], digits[3:6], digits[6:8], digits[8:]
    groups = ["sıfır", area, first, second, third]
    return " ".join(integer_to_words(int(group)) if group != "sıfır" else group
                    for group in groups)


def _is_valid_turkish_id(value):
    digits = _digits_only(value)
    if len(digits) != 11 or digits[0] == "0":
        return False
    nums = [int(ch) for ch in digits]
    odd_sum = sum(nums[i] for i in (0, 2, 4, 6, 8))
    even_sum = sum(nums[i] for i in (1, 3, 5, 7))
    tenth = ((odd_sum * 7) - even_sum) % 10
    eleventh = sum(nums[:10]) % 10
    return nums[9] == tenth and nums[10] == eleventh


@register
class PhoneNormalizer(Normalizer):
    """Convert Turkish phone numbers to spoken form: 0532 123 45 67 -> sıfır beş yüz otuz iki ..."""

    name = "phones"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        self._re = re.compile(
            r"(?<![\w+])"
            r"(?:(?:\+90|0090|90)[\s.-]*)?"
            r"\(?(0?[2-5]\d{2})\)?[\s.-]*"
            r"(\d{3})[\s.-]*(\d{2})[\s.-]*(\d{2})"
            r"(?!\d)"
        )

    def apply(self, text):
        if len(text) < 10 or _HAS_3_DIGITS.search(text) is None:
            return text

        def repl(m):
            spoken = _read_phone_number(m.group(0))
            return spoken if spoken is not None else m.group(0)
        return self._re.sub(repl, text)


@register
class TurkishIdNormalizer(Normalizer):
    """Convert valid Turkish identity numbers to digit-by-digit spoken form."""

    name = "turkish_ids"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        self._re = re.compile(r"(?<![\d+])([1-9](?:[\s.-]?\d){10})(?!\d)")

    def apply(self, text):
        if len(text) < 11 or _HAS_TC_CAND.search(text) is None:
            return text

        def repl(m):
            value = m.group(1)
            if not _is_valid_turkish_id(value):
                return m.group(0)
            return _read_digits(_digits_only(value))
        return self._re.sub(repl, text)


@register
class CompanyNormalizer(Normalizer):
    """Convert company and brand names to Turkish TTS spoken forms."""

    name = "companies"
    _requires_digit = False
    _may_add_digits = False

    def configure(self, **options):
        keys = [k.lower() for k in COMPANIES]
        self._re = re.compile(rf"(?<!\w)({_trie_pattern(keys, space_as_ws=True)})(?!\w)", re.IGNORECASE)
        self._single = {k: v for k, v in COMPANIES.items() if " " not in k}
        self._multi = {k: v for k, v in COMPANIES.items() if " " in k}
        self._single_keys = frozenset(self._single)
        self._multi_firsts = frozenset(k.split()[0] for k in self._multi)
        self._first_words = self._single_keys | self._multi_firsts
        self._multi_re = (
            re.compile(
                rf"(?<!\w)({_trie_pattern(self._multi.keys(), space_as_ws=True)})(?!\w)",
                re.IGNORECASE,
            )
            if self._multi else None
        )
        # Split multi/single path is exact when keys are pure \w/space tokens and
        # no multi-word replacement emits a word that matches a single-word key.
        self._can_split = (
            all(all(part.isalnum() for part in k.split(" ")) for k in COMPANIES)
            and not any(
                w in self._single
                for v in self._multi.values()
                for w in _WORD_RE.findall(v.lower())
            )
        )

    def apply(self, text):
        if self._can_split:
            words = _WORD_RE.findall(text.lower())
            if self._first_words.isdisjoint(words):
                return text
            if self._multi_re is not None and not self._multi_firsts.isdisjoint(words):
                multi = self._multi
                text = self._multi_re.sub(
                    lambda m: multi.get(_WS_RE.sub(" ", m.group(1).lower()), m.group(0)),
                    text,
                )
            if not self._single_keys.isdisjoint(words):
                single = self._single
                text = _WORD_RE.sub(lambda m: single.get(m.group(0).lower(), m.group(0)), text)
            return text

        def repl(m):
            key = _WS_RE.sub(" ", m.group(1).lower())
            return COMPANIES.get(key, m.group(0))

        return self._re.sub(repl, text)


@register
class TechnologyTermNormalizer(Normalizer):
    """Convert technology acronyms and product terms to Turkish TTS spoken forms."""

    name = "technology_terms"
    _requires_digit = False
    _may_add_digits = False

    def configure(self, **options):
        keys = list(TECHNOLOGY_TERMS)
        self._re = re.compile(rf"(?<!\w)({_trie_pattern(keys)})(?!\w)")
        # Every key begins with an ASCII alphanumeric word segment; scanning only
        # tokens starting with one of those characters guarantees zero false
        # negatives while skipping the trie regex completely on prose without hits.
        first_tokens: set[str] = set()
        ascii_first = True
        for key in keys:
            m = _WORD_RE.match(key)
            if m is None or not m.group(0).isascii():
                ascii_first = False
                break
            first_tokens.add(m.group(0))
        if ascii_first and first_tokens:
            self._first_tokens = frozenset(first_tokens)
            first_chars = "".join(sorted({tok[0] for tok in first_tokens}))
            self._cand_re = re.compile(rf"[{re.escape(first_chars)}][A-Za-z0-9]*")
        else:
            self._first_tokens = frozenset()
            self._cand_re = None

    def apply(self, text):
        if self._cand_re is not None and self._first_tokens.isdisjoint(self._cand_re.findall(text)):
            return text
        return self._re.sub(lambda m: TECHNOLOGY_TERMS[m.group(1)], text)


def _iban_checksum(digits: str) -> bool:
    """Validate a complete Turkish IBAN with the standard modulo-97 rule."""
    if _IBAN_SHAPE_RE.fullmatch(digits) is None:
        return False
    rearranged = digits[4:] + "T" + "R" + digits[2:4]
    numeric = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged)
    return int(numeric) % 97 == 1


@register
class IbanNormalizer(Normalizer):
    """Read a checksum-valid Turkish IBAN without exposing partial fragments."""

    name = "ibans"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        self._re = re.compile(r"(?<![A-Z0-9])((?:TR\d{2})(?:[ ]?\d{4}){5}[ ]?\d{2})(?![A-Z0-9])")

    def apply(self, text):
        if len(text) < 26 or "TR" not in text:
            return text

        def repl(m):
            compact = m.group(1).replace(" ", "")
            if not _iban_checksum(compact):
                return m.group(0)
            prefix = " ".join(_TURKISH_LETTERS[ch] for ch in compact[:2])
            return prefix + " " + _read_digits(compact[2:])
        return self._re.sub(repl, text)


# Turkish-formatted number pattern (thousands '.', decimal ','). Reused widely.
_NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"


@register
class NumberNormalizer(Normalizer):
    """Convert bare numbers (integer / decimal / signed) to words."""

    name = "numbers"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        # A sign is only read when it is not in the middle of a token (3-5 = a range).
        self._re = re.compile(
            rf"(?<![\w.,])([+-]?)({_NUM})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?"
        )

    def apply(self, text):
        if _HAS_DIGIT.search(text) is None:
            return text
        # A date-shaped value that the date normalizer rejected (for example
        # 31.04.2026) is one unresolved expression, not three bare numbers.
        # Compute protected spans lazily and advance with a single pointer (O(M + D)).
        protected_dates: list[tuple[int, int]] | None = None
        d_idx = 0
        n_dates = 0

        def repl(m):
            nonlocal protected_dates, d_idx, n_dates
            if protected_dates is None:
                protected_dates = _find_protected_dates(text)
                n_dates = len(protected_dates)
            if n_dates:
                m_start = m.start()
                while d_idx < n_dates and protected_dates[d_idx][1] <= m_start:
                    d_idx += 1
                if d_idx < n_dates and protected_dates[d_idx][0] <= m_start:
                    return m.group(0)
            return inflect_tail(read_number(m.group(1) + m.group(2)), m.group(3))
        return self._re.sub(repl, text)


@register
class FractionNormalizer(Normalizer):
    """Read common numeric fractions: ``2/3'ü`` -> ``iki bölü üçü``."""

    name = "fractions"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        self._re = re.compile(
            r"(?<![\w/])(\d+(?:,\d+)?)/(\d+(?:,\d+)?)(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?(?![\w/])"
        )

    def apply(self, text):
        if "/" not in text or _HAS_DIGIT.search(text) is None:
            return text

        def repl(m):
            if float(m.group(2).replace(",", ".")) == 0:
                return m.group(0)
            spoken = f"{read_number(m.group(1))} bölü {read_number(m.group(2))}"
            return inflect_tail(spoken, m.group(3))
        return self._re.sub(repl, text)


@register
class RangeNormalizer(Normalizer):
    """Read numeric ranges and scores while keeping their endpoint order."""

    name = "ranges"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        self._re = re.compile(
            rf"(?<![\w.,])({_NUM})\s*[-–]\s*({_NUM})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?(?![\w])"
        )

    def apply(self, text):
        if ("-" not in text and "–" not in text) or _HAS_DIGIT.search(text) is None:
            return text
        protected_dates: list[tuple[int, int]] | None = None
        d_idx = 0
        n_dates = 0

        def repl(m):
            nonlocal protected_dates, d_idx, n_dates
            if protected_dates is None:
                protected_dates = _find_protected_dates(text)
                n_dates = len(protected_dates)
            if n_dates:
                m_start = m.start()
                while d_idx < n_dates and protected_dates[d_idx][1] <= m_start:
                    d_idx += 1
                if d_idx < n_dates and protected_dates[d_idx][0] < m.end():
                    return m.group(0)
            return inflect_tail(
                f"{read_number(m.group(1))} tire {read_number(m.group(2))}", m.group(3)
            )

        return self._re.sub(repl, text)


@lru_cache(maxsize=256)
def _roman_to_int(value: str) -> int | None:
    values = _ROMAN_VALUES
    try:
        total = sum(
            -values[ch] if index + 1 < len(value) and values[ch] < values[value[index + 1]] else values[ch]
            for index, ch in enumerate(value)
        )
    except KeyError:
        return None
    # Re-rendering confirms canonical spelling and rejects forms such as IIV.
    thousands, remainder = divmod(total, 1000)
    rendered = "M" * thousands
    for amount, token in _ROMAN_RENDER_TABLE:
        count, remainder = divmod(remainder, amount)
        rendered += token * count
    return total if 0 < total <= 3999 and rendered == value else None


def _has_roman_period(text: str) -> bool:
    """Return True if *text* has a '.' preceded by [IVXLCDM] with >=2 trailing chars."""
    limit = len(text) - 2
    idx = text.find(".")
    while idx != -1 and idx < limit:
        if idx > 0 and text[idx - 1] in _ROMAN_UPPER:
            return True
        idx = text.find(".", idx + 1)
    return False


@register
class RomanNumeralNormalizer(Normalizer):
    """Read canonical Roman ordinals in unambiguous contextual forms.

    Contexts: before a capitalised word (``IV. Murat``); before the century word with any Turkish ending or
    plural (``XX. yüzyılda``, ``XIX. yüzyıllarda``, ``XX yüzyıl``, ``XX.yüzyıl``, ``XX. yy``), also two in a row
    (``XIX. ve XX. yüzyıllarda``) and in lower case when the period is there (``xx. yüzyıl``); and with an ordinal
    suffix (``XX'nci``, ``IV'üncü``). A century is at most 99, a lower-case one at most 30.
    """

    name = "roman_numerals"
    _requires_digit = False
    _may_add_digits = False

    _ROMAN = r"[IVXLCDM]+"
    _CENTURY_WORD = r"(?:[Yy]üzyıl\w*|YÜZYIL\w*|yy\b|YY\b)"
    _ORDINAL_SUFFIX = r"(?:inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü)"

    def configure(self, **options):
        roman, century = self._ROMAN, self._CENTURY_WORD
        self._period = re.compile(rf"(?<![A-Z])({roman})\.(?=\s+[A-ZÇĞİÖŞÜ])")
        # XIX. ve XX. yüzyıllarda: the first numeral of a pair that ends in a century
        self._chain = re.compile(rf"(?<!\w)({roman})\.(?=\s+(?:ve|veya|ile|ya da)\s+{roman}\.?\s*{century})")
        # XX. yüzyılda / XX.yüzyıl / XX yüzyıl
        self._century = re.compile(rf"(?<!\w)({roman})(?:\.(\s*)|(\s+))(?={century})")
        self._century_lower = re.compile(rf"(?<!\w)([ivxlcdmı]+)\.(\s*)(?={century})")
        self._suffix = re.compile(rf"(?<!\w)({roman})['’]?{self._ORDINAL_SUFFIX}(?!\w)")

    @staticmethod
    def _ordinal(token, limit=3999):
        number = _roman_to_int(token.upper())  # "ı".upper() is "I", so a Turkish-typed "xıx" reads as XIX
        if number is None or number > limit:
            return None
        return integer_to_ordinal(number)

    def apply(self, text):
        if "üzyıl" in text or "ÜZYIL" in text or "yy" in text or "YY" in text:
            def chain(m):
                word = self._ordinal(m.group(1), limit=99)
                return word if word is not None else m.group(0)

            def century(m):
                word = self._ordinal(m.group(1), limit=99)
                if word is None:
                    return m.group(0)
                return word + (m.group(2) or m.group(3) or " ")

            def century_lower(m):
                word = self._ordinal(m.group(1), limit=30)
                if word is None:
                    return m.group(0)
                return word + (m.group(2) or " ")

            if "." in text:
                text = self._chain.sub(chain, text)
            text = self._century.sub(century, text)
            if "." in text:
                text = self._century_lower.sub(century_lower, text)

        if "nc" in text:
            def plain_suf(m):
                word = self._ordinal(m.group(1))
                return word if word is not None else m.group(0)

            text = self._suffix.sub(plain_suf, text)

        if _has_roman_period(text):
            def plain_period(m):
                word = self._ordinal(m.group(1))
                return word if word is not None else m.group(0)

            text = self._period.sub(plain_period, text)

        return text


def _has_digit_dot(text: str) -> bool:
    """Return True if *text* has a '.' preceded by a digit with >=2 trailing chars."""
    limit = len(text) - 2
    idx = text.find(".")
    while idx != -1 and idx < limit:
        if idx > 0 and text[idx - 1].isdigit():
            return True
        idx = text.find(".", idx + 1)
    return False


@register
class OrdinalNormalizer(Normalizer):
    """Convert ordinals: 3'üncü -> üçüncü (apostrophe form), 3. -> üçüncü (period form).

    The period form requires whitespace + a non-whitespace char after the dot,
    so sentence-final periods are not affected.
    Disable with ``period_ordinals=False``.
    """

    name = "ordinals"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, period_ordinals: bool = True, **options):
        self._apos = re.compile(
            r"(?<!\d)(\d+)['’](?:inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü)\b",
            re.IGNORECASE,
        )
        # Period form: only on a digit-dot-space-word pattern (not at end of sentence).
        self._dot = re.compile(r"(?<!\d)(\d+)\.(?=\s+\S)") if period_ordinals else None

    def apply(self, text):
        has_apos = "'" in text or "’" in text
        has_dot = self._dot is not None and _has_digit_dot(text)
        if not has_apos and not has_dot:
            return text
        if has_apos:
            text = self._apos.sub(lambda m: integer_to_ordinal(int(m.group(1))), text)
        if has_dot and _has_digit_dot(text):
            text = self._dot.sub(lambda m: integer_to_ordinal(int(m.group(1))), text)
        return text


@register
class DateNormalizer(Normalizer):
    """DD.MM.YYYY / DD/MM/YYYY / DD-MM-YYYY -> 'on beş Mart iki bin yirmi dört'."""

    name = "dates"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        self._re = re.compile(
            r"(?<!\d)(\d{1,2})[./-](\d{1,2})[./-](\d{4})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?(?!\d)"
        )
        self._iso = re.compile(
            r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?(?!\d)"
        )

    def apply(self, text):
        if len(text) < 8 or ("." not in text and "/" not in text and "-" not in text):
            return text
        if _HAS_4_DIGITS.search(text) is None:
            return text

        def repl(m):
            day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            try:
                date(year, month, day)
            except ValueError:
                return m.group(0)        # invalid date: leave untouched
            spoken = f"{integer_to_words(day)} {MONTHS[month]} {integer_to_words(year)}"
            return inflect_tail(spoken, m.group(4))

        text = self._re.sub(repl, text)
        if "-" not in text:
            return text

        def iso_repl(m):
            year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
            try:
                date(year, month, day)
            except ValueError:
                return m.group(0)
            spoken = f"{integer_to_words(day)} {MONTHS[month]} {integer_to_words(year)}"
            return inflect_tail(spoken, m.group(4))

        return self._iso.sub(iso_repl, text)


@register
class TimeNormalizer(Normalizer):
    """HH:MM(:SS) -> 'on dört otuz'. ``prefix_hour=True`` prepends the word 'saat'."""

    name = "times"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, prefix_hour: bool = False, **options):
        self._prefix_hour = prefix_hour
        self._re = re.compile(
            r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?(?!\d)"
        )

    def apply(self, text):
        if ":" not in text or len(text) < 4:
            return text

        def repl(m):
            parts = []
            if self._prefix_hour:
                parts.append("saat")
            parts.append(integer_to_words(int(m.group(1))))
            minutes = int(m.group(2))
            if minutes != 0:
                parts.append(integer_to_words(minutes))
            if m.group(3) is not None:
                parts.append(integer_to_words(int(m.group(3))))
            return inflect_tail(" ".join(parts), m.group(4))
        return self._re.sub(repl, text)


@register
class PercentNormalizer(Normalizer):
    """In Turkish the percent sign is read BEFORE the number: %50 -> 'yüzde elli'."""

    name = "percent"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        # %50, % 50 and 50% forms.
        self._pre = re.compile(rf"%\s*({_NUM})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?")
        self._post = re.compile(rf"({_NUM})\s*%(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?")
        self._range = re.compile(
            rf"%\s*({_NUM})\s*[-–]\s*%?\s*({_NUM})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?(?![\w])"
        )

    def apply(self, text):
        if "%" not in text:
            return text
        # a range first: '%10-20' -> 'yüzde on tire yirmi' (was 'yüzde on-yirmi')
        if "-" in text or "–" in text:
            text = self._range.sub(
                lambda m: inflect_tail(f"yüzde {read_number(m.group(1))} tire {read_number(m.group(2))}", m.group(3)), text
            )
            if "%" not in text:
                return text
        text = self._pre.sub(
            lambda m: inflect_tail(f"yüzde {read_number(m.group(1))}", m.group(2)), text
        )
        if "%" not in text:
            return text
        return self._post.sub(
            lambda m: inflect_tail(f"yüzde {read_number(m.group(1))}", m.group(2)), text
        )


@register
class CurrencyNormalizer(Normalizer):
    """Convert currencies: 100 TL -> 'yüz lira', $50 -> 'elli dolar'."""

    name = "currency"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        # Alphabetic codes (TL, USD...) almost always TRAIL the number in Turkish
        # ("100 TL", never "TL 100"); only symbols ($ € £ ₺) may lead a number.
        symbols = sorted((c for c in CURRENCY if not c.isalpha()), key=len, reverse=True)
        all_codes = sorted(CURRENCY, key=len, reverse=True)
        sym_alt = "|".join(re.escape(c) for c in symbols)
        all_alt = _trie_pattern((c.lower() for c in all_codes))
        self._symbols = tuple(symbols)
        # Leading: symbols only ($50, ₺100).
        self._pre = re.compile(rf"({sym_alt})\s*({_NUM})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?")
        # Trailing: symbols or codes (100 TL, 100₺, 50$).
        self._post = re.compile(
            rf"({_NUM})\s*({all_alt})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?(?![a-zçğıöşü])",
            re.IGNORECASE,
        )

    @staticmethod
    def _spoken(number, label, suffix):
        currency = CURRENCY[label.lower()]
        major, sep, fractional = number.replace(".", "").partition(",")
        parts = [integer_to_words(int(major or "0")), currency]
        if fractional:
            minor = int((fractional + "00")[:2])
            if minor:
                minor_part = [integer_to_words(minor), _MINOR_CURRENCY_WORDS.get(currency, "kuruş")]
                # '0,85 TL' -> 'seksen beş kuruş' (was 'sıfır lira seksen beş kuruş')
                parts = minor_part if int(major or "0") == 0 else parts + minor_part
        return inflect_tail(" ".join(parts), suffix)

    def apply(self, text):
        if _HAS_DIGIT.search(text) is None:
            return text

        def post(m):
            return self._spoken(m.group(1), m.group(2), m.group(3))

        # Trailing form first so codes attach to the number on their left.
        text = self._post.sub(post, text)
        if any(sym in text for sym in self._symbols):
            def pre(m):
                return self._spoken(m.group(2), m.group(1), m.group(3))
            text = self._pre.sub(pre, text)
        return text


@register
class UnitNormalizer(Normalizer):
    """Expand units (only after a number): 5 km -> '5 kilometre'.

    Only the unit word is expanded here; the digits themselves are converted by
    the ``numbers`` normalizer.
    """

    name = "units"
    _requires_digit = True
    _may_add_digits = False

    def configure(self, **options):
        alt = _trie_pattern({u.lower() for u in UNITS})
        # A unit right after a digit, not followed by another letter/digit.
        self._re = re.compile(
            rf"(?<=\d)\s*({alt})(?:['’]([a-zA-ZçğıöşüÇĞİÖŞÜ]+))?(?![a-zçğıöşü0-9])",
            re.IGNORECASE,
        )

    def apply(self, text):
        if _HAS_DIGIT.search(text) is None:
            return text

        def repl(m):
            key = m.group(1)
            expansion = UNITS.get(key.lower()) or UNITS.get(key)
            return f" {inflect_tail(expansion, m.group(2))}" if expansion else key
        return self._re.sub(repl, text)


@register
class AbbreviationNormalizer(Normalizer):
    """Expand lexical abbreviations: Dr. -> doktor, vb. -> ve benzeri."""

    name = "abbreviations"
    _requires_digit = False
    _may_add_digits = False

    def configure(self, **options):
        keys = [k.lower() for k in ABBREVIATIONS]
        self._re = re.compile(rf"(?<!\w)({_trie_pattern(keys)})", re.IGNORECASE)
        if keys and all(k.endswith(".") and k[:-1].isalpha() for k in keys):
            self._stems = frozenset(k[:-1] for k in keys)
            self._min_len = min(len(k) - 1 for k in keys)
            self._max_len = max(len(k) - 1 for k in keys)
        else:
            self._stems = None

    def _has_candidate(self, text: str) -> bool:
        idx = text.find(".")
        if idx == -1:
            return False
        stems = self._stems
        min_len = self._min_len
        max_len = self._max_len
        while idx != -1:
            if idx >= min_len:
                start = idx - 1
                limit = idx - max_len - 1
                if limit < 0:
                    limit = 0
                while start >= limit and text[start].isalnum():
                    start -= 1
                wstart = start + 1
                if idx - wstart >= min_len and (wstart == 0 or text[wstart - 1] != "_"):
                    if text[wstart:idx].lower() in stems:
                        return True
            idx = text.find(".", idx + 1)
        return False

    def apply(self, text):
        if self._stems is not None and not self._has_candidate(text):
            return text
        return self._re.sub(lambda m: ABBREVIATIONS[m.group(1).lower()], text)


@register
class SymbolNormalizer(Normalizer):
    """Convert single-character symbols: & -> ve, @ -> et, ° -> derece."""

    name = "symbols"
    _requires_digit = False
    _may_add_digits = False

    def configure(self, **options):
        if SYMBOLS and all(len(s) == 1 for s in SYMBOLS):
            cls = "".join(re.escape(s) for s in SYMBOLS)
            self._re = re.compile(rf"([{cls}])")
        else:
            alt = "|".join(re.escape(s) for s in SYMBOLS)
            self._re = re.compile(rf"({alt})")

    def apply(self, text):
        return self._re.sub(lambda m: f" {SYMBOLS[m.group(1)]} ", text)


@register
class WhitespaceNormalizer(Normalizer):
    """Final cleanup: collapse extra whitespace, drop spaces before punctuation."""

    name = "whitespace"
    _requires_digit = False
    _may_add_digits = False

    def configure(self, **options):
        self._space_before_punct = re.compile(r" ([,.!?;:])")

    def apply(self, text):
        text = " ".join(text.split())
        if (
            " ," in text
            or " ." in text
            or " !" in text
            or " ?" in text
            or " ;" in text
            or " :" in text
        ):
            text = self._space_before_punct.sub(r"\1", text)
        return text
