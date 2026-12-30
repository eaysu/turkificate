# turkificate

A Turkish text normalization library. It converts numbers, dates, times,
phone numbers, Turkish identity numbers and IBANs, company names, technology
terms, abbreviations, currencies, percentages, fractions, ranges, Roman ordinals and symbols into their written
Turkish form. Productive suffix harmony is supported for common expressions.
Built for TTS pre-processing, search indexing and text cleaning.

> _"The language is the core of our being - Noam Chomsky"_ 

No external dependencies — pure standard library.

## Installation

```bash
pip install turkificate
```

Or from a local checkout:

```bash
pip install -e .
```

## Quick start

```python
import turkificate

turkificate.turkificate("Dr. Ahmet 15.03.2024'te %25 indirimle 1.250 TL ödedi.")
# "doktor Ahmet on beş Mart iki bin yirmi dörtte yüzde yirmi beş
#  indirimle bin iki yüz elli lira ödedi."
```

`turkificate()` is the main function; `normalize()` is a kept alias for the same call.

> The **output** is intentionally Turkish (e.g. `yüz`, `bin`, `Mart`) — that is the
> whole point of the library. Only the **code, API and docs** are in English.

## ASR mode (spoken -> written)

The reverse direction, for speech recognition output: number words become digits, and
percentages, times, dates, phone numbers and e-mail addresses take their written form.

```python
import turkificate

turkificate.asr("akışlı model bir virgül yirmi sekiz saniye ile çalışıyor")
# "Akışlı model 1,28 saniye ile çalışıyor"

turkificate.asr("bin dört yüz doksan dokuz virgül elli liralık işlem")
# "1499,50 liralık işlem"

turkificate.asr("saat dokuz kırk beşte ankarada buluşalım")
# "Saat 9.45'te Ankara'da buluşalım"

turkificate.asr("yüzde on beş indirim", case=False)    # no capitals added
# "%15 indirim"

turkificate.asr_digits("doksan yüz yirmi üç")          # scoring form, digit by digit
# "9 0 1 2 3"
```

What it reads back:

| Spoken | Written |
|---|---|
| bin dört yüz doksan dokuz virgül elli · on virgül yetmiş beş | 1499,50 · 10,75 |
| iki buçuk milyon · iki milyar beş yüz milyon | 2,5 milyon · 2,5 milyar |
| yüzde yirmi beşlik · yüzde yüz | %25'lik · %100 |
| on beş tire yirmi kişi · üç bölü dört · beş artı üç eşittir sekiz | 15-20 kişi · 3/4 · 5 + 3 = 8 |
| eksi on derece | -10 derece |
| yirmi birinci yüzyıl · anayasanın seksen dördüncü maddesi | 21. yüzyıl · anayasanın 84. maddesi |
| on beş mart iki bin yirmi dörtte · saat on sekiz onda | 15 Mart 2024'te · saat 18.10'da |
| sıfır beş yüz otuz iki dört yüz on sekiz kırk beş altmış yedi | 0532 418 45 67 |
| te re otuz üç sıfır sıfır sıfır altı … | TR33 0006 1005 1978 6457 8413 26 |
| burak nokta çelik et ci meyl nokta com · dabıl yu dabıl yu dabıl yu nokta gugıl nokta com | burak.celik@gmail.com · www.google.com |
| vatsaptan · türkseli · yu es bi · beş ge | WhatsApp'tan · Turkcell'i · USB · 5G |

What stays as words, on purpose:

- ordinals 1-9 (`birinci sıra`, `ikinci el`), approximate numbers (`üç beş kişi`, `bir iki gün`) and idioms
  (`yüz yüze`, `dört bir yanı`, `yedi düvel`), as Turkish spelling rules write them;
- a lone `bir` / `on` / `yüz` / `bin` without a number context (`bir şey`, `yüzüstü`);
- brand readings that are everyday words (`boş` is not Bosch, `git` is not Git, `yahu` is not Yahoo);
- a clock time with no `saat` or `gibi` next to it (`on dört otuz` -> `14 30`): it may be two numbers.

`inverse_normalize()` is an alias of `asr()`. Punctuation is not added. Numbers written by `turkificate()` read
back to the same digits: `asr(turkificate("1499,50"), case=False) == "1499,50"`.

The inverse normalizer (`itn.py`, `itn_names.py`) comes from the
[balbal](https://github.com/erayyap/balbal) package, version 0.9.0, under the Apache License 2.0
(see [LICENSE-APACHE](LICENSE-APACHE) and [NOTICE](NOTICE)).

## Selecting concepts

```python
from turkificate import TurkishNormalizer

tn = TurkishNormalizer(features=["numbers", "dates"])
tn.normalize("Saat 14:30, fiyat 99,90 TL")
# "Saat 14:30, fiyat doksan dokuz virgül doksan TL"  (times & currency untouched)
```

Enable or disable company/brand name normalization through the same feature list:

```python
TurkishNormalizer(features=["companies"]).normalize("Turkcell ve Vodafone")
# "türksel ve vodafon"

TurkishNormalizer(features=["companies"]).normalize("Google, Apple ve Microsoft")
# "gugıl, epıl ve maykrosoft"

TurkishNormalizer(features=["currency"]).normalize("Turkcell 100 TL")
# "Turkcell yüz lira"  (company names untouched)
```

Technology term normalization is also selectable:

```python
TurkishNormalizer(features=["technology_terms"]).normalize("GPT, FP16 ve API")
# "ci pi ti, ef pi on altı ve ey pi ay"

TurkishNormalizer(features=["numbers"]).normalize("GPT ve 2")
# "GPT ve iki"  (technology terms untouched)
```

### Normalize everything

Pass nothing (the default), or the explicit `"all"` keyword:

```python
TurkishNormalizer()                          # all concepts (default)
TurkishNormalizer(features="all")            # all concepts
TurkishNormalizer(features=["all"])          # all concepts
TurkishNormalizer(features=turkificate.ALL)  # all concepts
```

List available concepts with `turkificate.available_features()`.

| Concept | Description | Example |
|---|---|---|
| `emails` | e-mail addresses | `info@firma.com` → info et firma nokta com |
| `urls` | URLs | `https://firma.com/detay` → firma nokta com bölü detay |
| `phones` | Turkish phone numbers | `0532 123 45 67` → sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi |
| `turkish_ids` | valid Turkish identity numbers | `10000000146` → bir sıfır sıfır sıfır sıfır sıfır sıfır sıfır bir dört altı |
| `companies` | company and brand names | `Google` → gugıl, `Garanti BBVA` → Garanti bebevea |
| `technology_terms` | AI, ML and common technology terms | `GPT` → ci pi ti, `FP16` → ef pi on altı |
| `ibans` | checksum-valid Turkish IBANs | `TR330006100519786457841326` → te re üç üç sıfır… |
| `numbers` | integer / decimal / signed | `3,5` → üç virgül beş |
| `dates` | DD.MM.YYYY and ISO dates | `2024-03-15` → on beş Mart iki bin yirmi dört |
| `times` | HH:MM(:SS) | `14:30` → on dört otuz |
| `percent` | percent sign | `%50` → yüzde elli |
| `currency` | currencies | `100 TL` → yüz lira |
| `fractions` | fractions | `2/3'ü` → iki bölü üçü |
| `ranges` | numeric ranges / scores | `10-15` → on tire on beş |
| `ordinals` | ordinal numbers | `5'inci` → beşinci, `3. kat` → üçüncü kat |
| `roman_numerals` | contextual Roman ordinals | `IV. Murat` → dördüncü Murat; `XX. yüzyılda` → yirminci yüzyılda |
| `units` | units of measure | `42 km` → kırk iki kilometre, `-3 °C` → eksi üç derece |
| `abbreviations` | lexical abbreviations | `Dr.` → doktor |
| `symbols` | single-character symbols | `&` → ve, `×` → çarpı, `÷` → bölü |
| `whitespace` | whitespace cleanup | (always the final step) |

## Per-concept options

```python
tn = TurkishNormalizer(options={
    "times":   {"prefix_hour":     True},  # 09:05 → "saat dokuz beş"
    "ordinals": {"period_ordinals": False}, # disable "3. kat" → "üçüncü kat" (on by default)
})
```

## Custom pronunciation dictionary

Pass a per-instance dictionary to override bundled company and technology
pronunciations, or to add application-specific terms. Entries match complete
words or phrases case-insensitively and run before bundled lexical normalizers.

```python
from turkificate import TurkishNormalizer

tn = TurkishNormalizer(lexicon={
    "OpenAI": "open ey ay",
    "Acme Labs": "ekmi lebs",
})
tn.normalize("OpenAI ve Acme Labs")
# "open ey ay ve ekmi lebs"
```

For a one-off call, use `turkificate.normalize_with_lexicon(text, lexicon)`.

## Per-concept helpers

```python
turkificate.normalize_numbers("3 elma")               # "üç elma"
turkificate.normalize_emails("info@firma.com")         # "info et firma nokta com"
turkificate.normalize_urls("https://firma.com/detay")  # "firma nokta com bölü detay"
turkificate.normalize_phones("0532 123 45 67")
turkificate.normalize_turkish_ids("10000000146")
turkificate.normalize_companies("Google ve Apple")       # "gugıl ve epıl"
turkificate.normalize_technology_terms("GPT ve API")     # "ci pi ti ve ey pi ay"
turkificate.normalize_ibans("TR330006100519786457841326")
turkificate.normalize_dates(...)
turkificate.normalize_currency(...)
# normalize_times, normalize_percent, normalize_fractions, normalize_ranges,
# normalize_ordinals, normalize_roman_numerals, normalize_units,
# normalize_abbreviations, normalize_symbols
```

Direct number engine:

```python
from turkificate import integer_to_words, integer_to_ordinal, read_number
integer_to_words(1_000_000)   # "bir milyon"
integer_to_ordinal(4)         # "dördüncü"
read_number("1.234,5")        # "bin iki yüz otuz dört virgül beş"
```

## Adding a new concept

Subclass `Normalizer` and register it with `@register`:

```python
from turkificate import Normalizer, register
import re

@register
class EmojiNormalizer(Normalizer):
    name = "emoji"

    def configure(self, **opts):
        self._re = re.compile(r":\)")

    def apply(self, text):
        return self._re.sub("gülen yüz", text)
```

It is now usable via `TurkishNormalizer(features=["emoji", ...])` or `"all"`.

## Architecture

- **Strategy** — each concept is an independent class with a common `Normalizer` interface.
- **Pipeline (Chain)** — normalizers run in order; number-bearing concepts run before the bare `numbers` concept to avoid double conversion.
- **Registry + Facade** — concepts are selected by name; `TurkishNormalizer` composes them.

Optimization: every regex is compiled once in the constructor; the abbreviation,
unit and currency dictionaries are compiled into a single alternation regex; the
number-to-words engine is `lru_cache`-d; and because `apply` is pure, a single
instance is reused across thousands of calls.

## Ambiguity-aware results

`normalize()` preserves the original eager string API. For callers that need to
identify a potentially ambiguous dotted number, use `normalize_detailed()`:

```python
from turkificate import TurkishNormalizer, NormalizationAmbiguityError

tn = TurkishNormalizer()
tn.normalize_detailed("Sürüm 1.234 hazır.", ambiguity_policy="preserve")
# NormalizationResult(text='Sürüm 1.234 hazır.', complete=False, issues=(...))

# Existing behaviour remains available explicitly.
tn.normalize_detailed("Sürüm 1.234 hazır.", ambiguity_policy="eager")
# "Sürüm bin iki yüz otuz dört hazır." with an ambiguity issue

try:
    tn.normalize_detailed("Sürüm 1.234 hazır.", ambiguity_policy="reject")
except NormalizationAmbiguityError:
    pass
```

Issues use zero-based Python character offsets in the original text. Current
ambiguity detection intentionally covers bare dotted thousands forms; the API is
designed to gain further ambiguity checks without changing `normalize()`.

## Known limits (roadmap)

- The period ordinal form (`3. kat` → "üçüncü kat") is enabled by default. It requires whitespace + a non-whitespace character after the dot, so sentence-final periods are safe. Disable with `period_ordinals=False`.
- The number engine is one-way; the reverse direction (words → digits) is not yet implemented.
- The suffix layer handles common case, possessive and derivational endings; it
  is not a full Turkish morphological analyser.
- Roman numerals are deliberately normalized only in contextual ordinal forms
  such as `IV. Murat`; bare `IV` remains unchanged. Before the century word the
  numeral is read with any ending (`XX. yüzyılda`, `XIX. ve XX. yüzyıllarda`,
  `XX yüzyıl`, `xx. yüzyıl`, `XX'nci yüzyıl`); a century is at most 99, and a
  lower-case numeral needs the period and must be 30 or less.
- Dates are validated against the Gregorian calendar; invalid values such as
  `31.04.2026` and `29.02.2025` remain unchanged.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## Publishing

This repo ships a GitHub Actions workflow (`.github/workflows/publish.yml`) that
publishes to PyPI via Trusted Publishing (no API tokens) when you create a
GitHub Release. See the project README section below or the PyPI docs on
trusted publishers.

## License

MIT — see [LICENSE](LICENSE). The ASR-mode files `itn.py` and `itn_names.py` are
Apache-2.0 — see [LICENSE-APACHE](LICENSE-APACHE) and [NOTICE](NOTICE).
