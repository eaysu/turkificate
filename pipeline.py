"""Pipeline (Chain) and TurkishNormalizer (Facade).

The Pipeline applies the selected normalizers IN ORDER. TurkishNormalizer brings
together name-based selection, ordering and per-concept options behind one API.
"""

import re

from .base import Normalizer, get_registry
from . import normalizers as _n  # noqa: F401  (import triggers registration)
from .results import NormalizationAmbiguityError, NormalizationIssue, NormalizationResult

__all__ = ["Pipeline", "TurkishNormalizer", "DEFAULT_ORDER", "ALL"]

#: Sentinel value to select every registered concept.
ALL = "all"

_HAS_DIGIT = _n._HAS_DIGIT
_AMBIGUOUS_NUMBER_RE = re.compile(r"(?<![\w.,])\d{1,3}(?:\.\d{3})+(?![\w.,])")
# Base-4096 encoding using BMP Private Use Area U+E100..U+F0FF (4096 code points).
# Stays strictly inside BMP PUA (outside \w, \d, \s, and every normalizer grammar)
# for any number of matches.
_PUA_START = "\ue000"
_PUA_END = "\ue001"
_PUA_PAD = "\ue002"
_PUA_BASE = 0xE100
_PUA_RADIX = 4096
_PUA_SENTINEL_RE = re.compile(r"\ue000[\ue100-\uf0ff]+\ue001")


def _encode_sentinel(index: int, prefix: str = "") -> str:
    if index < _PUA_RADIX:
        return f"{_PUA_START}{prefix}{chr(_PUA_BASE + index)}{_PUA_END}"
    chars = []
    n = index
    while True:
        n, rem = divmod(n, _PUA_RADIX)
        chars.append(chr(_PUA_BASE + rem))
        if n == 0:
            break
    return f"{_PUA_START}{prefix}{''.join(reversed(chars))}{_PUA_END}"

# Default execution order.
# emails/urls first so raw @ and dots are consumed before the symbol normalizer.
# Number-bearing concepts run before bare "numbers" to avoid double conversion.
DEFAULT_ORDER = [
    "emails",
    "urls",
    "custom_lexicon",
    "phones",
    "turkish_ids",
    "companies",
    "technology_terms",
    "ibans",
    "dates",
    "times",
    "percent",
    "currency",
    "fractions",
    "ranges",
    "ordinals",
    "roman_numerals",
    "units",
    "numbers",
    "abbreviations",
    "symbols",
    "whitespace",
]


class Pipeline:
    """An immutable chain that runs a sequence of normalizers in order."""

    def __init__(self, normalizers: list[Normalizer]):
        self._normalizers = list(normalizers)
        self._plan = [
            (
                normalizer,
                getattr(normalizer, "_requires_digit", False),
                getattr(normalizer, "_may_add_digits", True),
            )
            for normalizer in self._normalizers
        ]

    def __call__(self, text: str) -> str:
        has_digit = None
        for normalizer, requires_digit, may_add_digits in self._plan:
            if requires_digit:
                if has_digit is None:
                    has_digit = _HAS_DIGIT.search(text) is not None
                if not has_digit:
                    continue
            new_text = normalizer.apply(text)
            if new_text is not text:
                text = new_text
                if may_add_digits or has_digit is True:
                    has_digit = None
        return text

    @property
    def steps(self) -> list[str]:
        return [n.name for n in self._normalizers]

    def __repr__(self) -> str:
        return f"Pipeline({' -> '.join(self.steps)})"


class TurkishNormalizer:
    """Main entry point for Turkish text normalization (Facade).

    Parameters
    ----------
    features : concept names to use. Accepts:
        - ``None`` (default) or ``"all"`` -> every registered concept
        - a list such as ``["numbers", "dates"]`` (or a list containing ``"all"``)
        - a single concept name as a string
    order : a custom execution order (only selected concepts are considered).
    options : per-concept options, e.g. ``{"times": {"prefix_hour": True}}``.
    lexicon : optional source-to-pronunciation mapping that overrides bundled
        lexical concepts for this normalizer instance.

    Examples
    --------
    >>> tn = TurkishNormalizer(features=["numbers", "dates"])
    >>> tn.normalize("15.03.2024 tarihinde 3 elma aldım.")
    'on beş Mart iki bin yirmi dört tarihinde üç elma aldım.'

    >>> TurkishNormalizer(features="all").normalize("%50")
    'yüzde elli'
    """

    def __init__(self, features=None, *, order=None, options=None, lexicon=None):
        registry = get_registry()
        options = dict(options or {})
        if lexicon is not None:
            if "custom_lexicon" in options:
                raise ValueError("Pass a custom lexicon through either lexicon or options, not both")
            options["custom_lexicon"] = {"entries": lexicon}

        selected = self._resolve_features(features, registry)
        if lexicon is not None and "custom_lexicon" in registry and "custom_lexicon" not in selected:
            selected.append("custom_lexicon")

        unknown = [f for f in selected if f not in registry]
        if unknown:
            raise ValueError(
                f"Unknown concept(s): {unknown}. "
                f"Available: {sorted(registry)} (or {ALL!r})"
            )

        # 'whitespace' is always appended for final cleanup, even if not selected.
        if "whitespace" not in selected and "whitespace" in registry:
            selected.append("whitespace")

        sequence = order or DEFAULT_ORDER
        ordered = [name for name in sequence if name in selected]
        # Append any selected concept that is not present in the order.
        ordered += [name for name in selected if name not in ordered]

        self.features = ordered
        normalizers = [registry[name](**options.get(name, {})) for name in ordered]
        self._pipeline = Pipeline(normalizers)

    @staticmethod
    def _resolve_features(features, registry) -> list[str]:
        if features is None or features == ALL:
            return list(registry)
        if isinstance(features, str):
            return list(registry) if features == ALL else [features]
        features = list(features)
        if ALL in features:
            return list(registry)
        return features

    def normalize(self, text: str) -> str:
        return self._pipeline(text)

    def normalize_detailed(self, text: str, *, ambiguity_policy: str = "eager") -> NormalizationResult:
        """Normalize *text* and report known ambiguous numeric expressions.

        ``eager`` keeps the long-standing :meth:`normalize` behaviour. ``preserve``
        leaves bare dotted thousands forms such as ``1.234`` intact, while
        ``reject`` raises :class:`NormalizationAmbiguityError`.  The offsets in
        issues are zero-based Python character offsets in the original input.
        """
        if ambiguity_policy not in {"eager", "preserve", "reject"}:
            raise ValueError("ambiguity_policy must be 'eager', 'preserve', or 'reject'")

        if "." in text and _HAS_DIGIT.search(text) is not None:
            issues = tuple(
                NormalizationIssue(
                    match.start(), match.end(), "ambiguous_number",
                    "Bare dotted number may be a thousands grouping, version, or identifier.",
                )
                for match in _AMBIGUOUS_NUMBER_RE.finditer(text)
            )
        else:
            issues = ()
        if issues and ambiguity_policy == "reject":
            raise NormalizationAmbiguityError(issues)
        if not issues or ambiguity_policy == "eager":
            return NormalizationResult(self.normalize(text), not issues, issues)

        # Private-use sentinels are outside the library's normalization grammar.
        # Add a PUA pad prefix if the input itself contains U+E000 so sentinels
        # cannot collide with pre-existing text.
        prefix = ""
        if _PUA_START in text:
            while f"{_PUA_START}{prefix}" in text:
                prefix += _PUA_PAD

        protected: dict[str, str] = {}
        parts: list[str] = []
        cursor = 0
        for index, issue in enumerate(issues):
            parts.append(text[cursor:issue.start])
            # Multi-char base-4096 BMP PUA encoding stays free of digits and \w
            # for an arbitrary number of matches without overflowing U+F8FF.
            token = _encode_sentinel(index, prefix)
            protected[token] = text[issue.start:issue.end]
            parts.append(token)
            cursor = issue.end
        parts.append(text[cursor:])
        guarded = "".join(parts)

        normalized = self.normalize(guarded)
        sentinel_re = (
            _PUA_SENTINEL_RE
            if not prefix
            else re.compile(rf"{_PUA_START}{re.escape(prefix)}[\ue100-\uf0ff]+{_PUA_END}")
        )
        normalized = sentinel_re.sub(lambda m: protected.get(m.group(0), m.group(0)), normalized)
        return NormalizationResult(normalized, False, issues)

    def __call__(self, text: str) -> str:
        return self._pipeline(text)

    def __repr__(self) -> str:
        return f"TurkishNormalizer({self._pipeline!r})"
