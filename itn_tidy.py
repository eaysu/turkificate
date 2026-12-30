"""Display fixes after ITN, from real use on the phone (24 Dec 2026):
'22 nokta 45' -> '22.45', '22 virgül 5' -> '22,5', 'saat 18 10' / '18 10 gibi' -> '18.10', '33000000' -> '33 milyon', 's 3' -> 'S3'."""
import re

from .itn import low as _tr_low
from .normalizers import _trie_pattern

SUF = r"((?:'[a-zçğıöşü]+)?)(?![\w'])"
AROUND = r"(?=\s+(?:gibi|civarı|civarında|civarları|sularında|sıralarında)\b)"
CLOCK = r"([01]?\d|2[0-3]) ([0-5]\d)"

_HAS_DIGIT = re.compile(r"\d")
_HAS_CLOCK_PAIR = re.compile(r"\d [0-5]\d")
_HAS_MODEL_LETTER = re.compile(r"[abcçdfghjklmnpqrsştvwxyz] \d")
_HAS_10_DIGITS = re.compile(r"\d{10}")
_HAS_DIGIT_APOS = re.compile(r"\d'")
_HAS_DIGIT_SPACE_DIGIT = re.compile(r"\d \d")
_HAS_EKSI_DIGIT = re.compile(r"eksi \d", re.I)
_WS_RE = re.compile(r"\s")

# Precompiled regexes for tidy()
_RE_MILLION = re.compile(r"(?<![\w.,'])(\d{7,12})" + SUF)
_RE_DEC = (
    (
        " nokta ",
        re.compile(r"(?<![\w.,'])(?<!\d )([Bb]ir) nokta (?=\d{1,3}(?![\w])(?! \d))"),
        "1.",
        re.compile(r"(?<![\w.,'])(?<!\d )(\d{1,12}) nokta (?=\d{1,3}(?![\w])(?! \d))"),
        r"\1.",
    ),
    (
        " virgül ",
        re.compile(r"(?<![\w.,'])(?<!\d )([Bb]ir) virgül (?=\d{1,3}(?![\w])(?! \d))"),
        "1,",
        re.compile(r"(?<![\w.,'])(?<!\d )(\d{1,12}) virgül (?=\d{1,3}(?![\w])(?! \d))"),
        r"\1,",
    ),
)
_RE_CLOCK_SUF = re.compile(r"\b(saat|saati) " + CLOCK + r"('[a-zçğıöşü]+)(?![\w'])", re.I)
_RE_CLOCK = re.compile(r"\b(saat|saati) " + CLOCK + SUF + r"(?! \d)", re.I)
_RE_AROUND = re.compile(r"(?<![\d.,'] )(?<![\w.,'])" + CLOCK + AROUND)
_RE_MODEL_LETTER = re.compile(
    r"(?<![\w.'])(?<!\b\w )([abcçdfghjklmnpqrsştvwxyz]) (\d{1,2})" + SUF + r"(?! \d| [a-zçğıöşü]\b)"
)


def _million(m):
    n = int(m[1])
    if n < 10 ** 6 or n % 10 ** 5:
        return m[0]
    return f"{n // 10 ** 6}{f',{n // 10 ** 5 % 10}' if n % 10 ** 6 else ''} milyon{m[2][1:]}"


def _around(m):
    h, d = int(m[1]), int(m[2])
    return m[0] if 0 < d - h <= 10 else f"{m[1]}.{m[2]}"  # 'on beş yirmi gibi' is a range


def _model_letter(m):
    return m[0] if m[1] == "a" and int(m[2]) > 9 else f"{m[1].upper()}{m[2]}{m[3]}"


def tidy(out, spoken):
    if _HAS_DIGIT.search(out) is None:
        return out
    if "milyon" in spoken:
        out = _RE_MILLION.sub(_million, out)
    if " nokta " in out or " virgül " in out:
        for needle, bir_re, bir_rep, num_re, num_rep in _RE_DEC:
            if needle in out:
                # 'bir virgül 28' -> '1,28': a lone 'bir' is a word for ITN, but before 'virgül <digits>' it is the number one
                out = bir_re.sub(bir_rep, out)
                # the whole part may be any length: '1499 virgül 50' -> '1499,50' (was 1-3 digits only)
                out = num_re.sub(num_rep, out)
    # a suffixed minute ends the time, so a number may follow ('saat 9 45'te 1247 lira' -> "saat 9.45'te 1247 lira")
    if "saat" in out or (not out.islower() and "saat" in out.lower()):
        if "'" in out:
            out = _RE_CLOCK_SUF.sub(r"\1 \2.\3\4", out)
        out = _RE_CLOCK.sub(r"\1 \2.\3\4", out)
    if (
        ("gibi" in out or "civar" in out or "sularında" in out or "sıralarında" in out)
        and _HAS_CLOCK_PAIR.search(out) is not None
    ):
        out = _RE_AROUND.sub(_around, out)
    if _HAS_MODEL_LETTER.search(out) is not None:
        out = _RE_MODEL_LETTER.sub(_model_letter, out)
    return out


# ---- ASR-mode rules (turkificate 0.3.0): forms the balbal ITN leaves as words ------------------------------------------------------------
NUM_WORD = {"bir": 1, "on": 10, "yüz": 100, "bin": 1000}          # the stems ITN keeps as words when they stand alone
_LONE = r"(?<![\w.,'])(bir|on|yüz|bin)"
_OP = r"(virgül|nokta|tire|bölü|artı|çarpı|eşittir)"
MONTHS = "ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık"
UNIT_WORDS = ("kilometre|metre|santimetre|milimetre|kilogram|gram|miligram|litre|mililitre|derece|saniye|dakika|saat|gün|hafta|ay|yıl|"
              "kilobayt|megabayt|gigabayt|terabayt|bayt|kilovat|vat|volt|amper|hertz|megahertz|gigahertz|kalori|kilokalori|metrekare|"
              "kişi|adet|tane|kez|defa|sayfa|kat|numara|lira|kuruş|dolar|avro|euro|sterlin|frank|yen")
_ORD = {"onuncu": 10, "yirminci": 20, "otuzuncu": 30, "kırkıncı": 40, "ellinci": 50, "altmışıncı": 60, "yetmişinci": 70,
        "sekseninci": 80, "doksanıncı": 90, "yüzüncü": 100, "bininci": 1000}
_UNITS_ORD = {"birinci": 1, "ikinci": 2, "üçüncü": 3, "dördüncü": 4, "beşinci": 5, "altıncı": 6, "yedinci": 7, "sekizinci": 8,
              "dokuzuncu": 9}
_ORD_ALL = {**_ORD, **_UNITS_ORD}
_PCT_SUF = r"(lık|lik|luk|lük|lı|li|lu|lü|ten|tan|den|dan|te|ta|de|da|e|a|ı|i|u|ü|ya|ye|yı|yi|yu|yü)"
_NUM_STEMS = sorted(["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz", "on", "yirmi", "otuz", "kırk", "elli",
                     "altmış", "yetmiş", "seksen", "doksan", "yüz", "bin", "dörd", "yed"], key=len, reverse=True)
_DECADE_VAL = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90,
               "yüz": 100, "bin": 1000}

_WORDS = {0: "sıfır", 1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş", 6: "altı", 7: "yedi", 8: "sekiz", 9: "dokuz", 10: "on",
          15: "on beş", 20: "yirmi", 30: "otuz", 40: "kırk", 50: "elli", 60: "altmış"}
_APPROX = {(a, a + 1) for a in range(1, 9)} | {(a, a) for a in range(1, 10)} | {(3, 5), (5, 10), (10, 15), (15, 20), (10, 20),
           (20, 30), (30, 40), (40, 50), (50, 60)}
# idioms with number words: never digits ('yüz yüze' was '100 100'e')
_IDIOMS = re.compile(r"\b(yüz yüze|yedi düvel|dokuz doğur\w*|iki gözüm\w*|kırk yılda bir|yedi kat yerin|dört bir yan\w*|"
                     r"bir çırpıda|üç aşağı beş yukarı|iki dirhem bir çekirdek|kırk dereden su|yedisinden yetmişine|dört gözle|"
                     r"bir iki derken|iki ayağı bir pabuç\w*|tek tük)\b", re.I)
_JOIN = "\u2060"                                                           # word joiner: ITN sees one token, the text reads the same

# Precompiled regexes for asr_rules()
_MONTHS_TRIE = _trie_pattern(MONTHS.split("|"))
_UNITS_TRIE = _trie_pattern(UNIT_WORDS.split("|"))
_STEMS_TRIE = _trie_pattern(_NUM_STEMS)
_ORD_TRIE = _trie_pattern(_ORD_ALL.keys())
_OP_TRIE = _trie_pattern(("virgül", "nokta", "tire", "bölü", "artı", "çarpı", "eşittir"))

_RE_LONE_OP = re.compile(_LONE + rf"(?= ({_OP_TRIE}) \d)", re.I)
_RE_HAS_OP = re.compile(rf" {_OP_TRIE} \d", re.I)
_RE_OP_LONE = re.compile(r"(?<=\d )(tire|bölü) (bir|on|yüz|bin)(?![\w'])")
_RE_YUZDE_LONE = re.compile(r"\b(yüzde) (on|yüz)(?![\w'])", re.I)
_RE_LONE_MONTH = re.compile(_LONE + rf"(?= {_MONTHS_TRIE}\b)", re.I)
_RE_HAS_MONTH = re.compile(rf" {_MONTHS_TRIE}\b", re.I)
_RE_LONE_UNIT = re.compile(rf"(?<![\w.,'])(on|yüz|bin)(?= {_UNITS_TRIE}\b)", re.I)
_RE_HAS_ON_YUZ_BIN = re.compile(r"(?:on|yüz|bin) ", re.I)
_RE_HAS_ORD_WORD = re.compile(rf"{_ORD_TRIE}(?![\w'])", re.I)
_RE_VIRGUL_DEC = re.compile(r"(?<![\w.,'])(?<!\d )(\d{1,12}) virgül (?=\d{1,3}(?![\w])(?! \d))")
_RE_YUZDE_NUM = re.compile(r"\byüzde (\d+(?:,\d+)?)", re.I)
_RE_YUZDE_SUF = re.compile(rf"\byüzde ((?:{_STEMS_TRIE} )*)({_STEMS_TRIE}){_PCT_SUF}(?![\w'])", re.I)
_RE_RANGE = re.compile(r"(%?\d+(?:,\d+)?) tire (%?\d+(?:,\d+)?)(?![\d,])")
_RE_FRAC = re.compile(r"(?<![\w.,/])(\d+) bölü (\d+)(?![\w.,/])")
_RE_ARTI = re.compile(r"(?<=\d) artı (?=\d)")
_RE_CARPI = re.compile(r"(?<=\d) çarpı (?=\d)")
_RE_ESITTIR = re.compile(r"(?<=\d) eşittir (?=\d)")
_RE_EKSI_MID = re.compile(r"(?<=\d) eksi (?=\d)(?=[^.]*[=+×])")
_RE_EKSI_AFTER_OP = re.compile(r"(?<=[=+×-]) eksi (?=\d)")
_RE_EKSI_LEAD = re.compile(r"(?:(?<=^)|(?<=[\s(]))eksi (\d+(?:,\d+)?)(?= (?:derece|puan|kat|metre)\b|[.,]|$)", re.I)
_RE_ORD_APOS = re.compile(r"(?<![\w.,'])(\d+)'(?:ıncı|inci|uncu|üncü|ncı|nci|ncu|ncü)(?![\w'])")
_RE_ORD_WORD = re.compile(rf"(?<![\w.,'])(?:(\d+) )?({_ORD_TRIE})(?![\w'])", re.I)
_RE_MILYAR_MILYON = re.compile(r"(?<![\w.,'])(\d{1,3}) milyar (\d{1,3}) milyon\b")
_RE_MILYAR_NUM = re.compile(r"(?<![\w.,'])(\d{1,3}) milyar (\d{1,9})(?![\w.,'])(?! (?:milyon|bin)\b)")
_RE_BIG_MILYAR = re.compile(r"(?<![\w.,'])(\d{10,13})" + SUF)
_RE_APPROX = re.compile(r"(?<![\w.,'/-] )(?<![\w.,'/-])(\d{1,2}) (\d{1,2})(?= [a-zçğıöşü])(?! \d)")
_RE_DECADE = re.compile(
    rf"(?<![\w.,'])((?:{_STEMS_TRIE} )*)(on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin)(lı|li|lu|lü)(?= yıl)"
)
_RE_IBAN = re.compile(r"\bTR((?:\s*\d)+)")


def protect(text):
    """Before ITN: glue idioms into one token so number words in them stay words."""
    if " " not in text:
        return text
    return _IDIOMS.sub(lambda m: m[0].replace(" ", _JOIN), text)


def restore(text):
    return text.replace(_JOIN, " ") if _JOIN in text else text


def _lone(m):
    val = NUM_WORD.get(_tr_low(m[1]))
    return str(val) if val is not None else m[0]


def _ordinal(m):
    """'yirminci yüzyıl' -> '20. yüzyıl', '20 birinci' -> '21.', '100 onuncu' -> '110.'. 1-9 alone stay words ('birinci sıra')."""
    head = m[1]
    val = _ORD_ALL.get(_tr_low(m[2]))
    if val is None:
        return m[0]
    if head is None:
        return f"{val}." if val >= 10 else m[0]
    h = int(head)
    if (val < 10 and h % 10 == 0) or (val < 100 and h % 100 == 0) or (val < 1000 and h % 1000 == 0):
        return f"{h + val}."
    return m[0]


def _pct_suffix(m, itn):
    """'yüzde üçlük' -> "%3'lük", 'yüzde yirmi beşten' -> "%25'ten" (ITN leaves a suffixed number word alone)."""
    words, last, suf = m[1] or "", m[2], m[3]
    num = itn((words + last).strip())
    if not num.isdigit() and not words and last.lower() in NUM_WORD:   # 'yüzde onu': a lone stem is a number here
        num = str(NUM_WORD[last.lower()])
    return f"%{num}'{suf}" if num.isdigit() else m[0]


def _big(m, unit, size):
    n = int(m[1])
    if n < size or n % (size // 10):
        return m[0]
    return f"{n // size}{f',{n // (size // 10) % 10}' if n % size else ''} {unit}{m[2][1:]}"


def _iban(m):
    digits = _WS_RE.sub("", m[1])
    if len(digits) != 24:
        return m[0]
    s = "TR" + digits
    return " ".join(s[i:i + 4] for i in range(0, len(s), 4))


def _range_repl(m):
    return f"{m[1]}-{m[2].lstrip('%') if m[1].startswith('%') else m[2]}"


def _ord_apos_repl(m):
    return m[1] + "." if int(m[1]) >= 10 else m[0]


def _milyar_milyon_repl(m):
    return f"{m[1]},{int(m[2]) // 100} milyar" if int(m[2]) % 100 == 0 else m[0]


def _milyar_num_repl(m):
    return str(int(m[1]) * 10 ** 9 + int(m[2]))


def _big_milyar_repl(m):
    return _big(m, "milyar", 10 ** 9)


def _approx_repl(m):
    pair = (int(m[1]), int(m[2]))
    return f"{_WORDS[pair[0]]} {_WORDS[pair[1]]}" if pair in _APPROX else m[0]


def asr_rules(out, itn):
    """Run after tidy(): lone bir / on / yüz / bin where the context makes them numbers, ranges, fractions, arithmetic,
    negatives, ordinals from 10 up, a suffixed percentage, milyar, IBAN. ``itn`` reads number words (itn_text)."""
    has_digit = _HAS_DIGIT.search(out) is not None
    out_low = out if out.islower() else out.lower()
    has_yuzde = "yüzde" in out_low
    has_eks = "eks" in out_low
    has_nc = "nc" in out_low

    # lone stems: before an operator and a digit, after 'digit tire/bölü', after 'yüzde', before a month or a unit
    if has_digit:
        if _RE_HAS_OP.search(out) is not None:
            out = _RE_LONE_OP.sub(_lone, out)
        if " tire " in out or " bölü " in out:
            out = _RE_OP_LONE.sub(lambda m: f"{m[1]} {NUM_WORD[m[2]]}", out)
    if has_yuzde:
        new_out = _RE_YUZDE_LONE.sub(lambda m: f"%{NUM_WORD[m[2].lower()]}", out)
        if new_out is not out:
            out = new_out
            has_digit = True
    if _RE_HAS_MONTH.search(out) is not None:
        new_out = _RE_LONE_MONTH.sub(_lone, out)
        if new_out is not out:
            out = new_out
            has_digit = True
    if _RE_HAS_ON_YUZ_BIN.search(out) is not None:
        new_out = _RE_LONE_UNIT.sub(_lone, out)
        if new_out is not out:
            out = new_out
            has_digit = True

    # decimals made possible by the lone-stem rule ('10 virgül 75' -> '10,75')
    if has_digit and " virgül " in out:
        out = _RE_VIRGUL_DEC.sub(r"\1,", out)

    # percentages
    if has_yuzde:
        if has_digit:
            out = _RE_YUZDE_NUM.sub(r"%\1", out)
        new_out = _RE_YUZDE_SUF.sub(lambda m: _pct_suffix(m, itn), out)
        if new_out is not out:
            out = new_out
            has_digit = True

    # ranges, fractions, arithmetic between numbers
    if has_digit:
        if " tire " in out:
            out = _RE_RANGE.sub(_range_repl, out)
        if " bölü " in out:
            out = _RE_FRAC.sub(r"\1/\2", out)
        if " artı " in out:
            out = _RE_ARTI.sub(" + ", out)
        if " çarpı " in out:
            out = _RE_CARPI.sub(" × ", out)
        if " eşittir " in out:
            out = _RE_ESITTIR.sub(" = ", out)
        if " eksi " in out:
            out = _RE_EKSI_MID.sub(" - ", out)          # '5 eksi 3' is a sum only next to another operator
            out = _RE_EKSI_AFTER_OP.sub(" -", out)
        if has_eks and _HAS_EKSI_DIGIT.search(out) is not None:
            out = _RE_EKSI_LEAD.sub(r"-\1", out)
        # ordinals from 10 up: "21'inci" -> '21.'
        if "'" in out and _HAS_DIGIT_APOS.search(out) is not None:
            out = _RE_ORD_APOS.sub(_ord_apos_repl, out)

    # ordinals from 10 up: 'yirminci' -> '20.', '20 birinci' -> '21.'
    if has_nc and _RE_HAS_ORD_WORD.search(out) is not None:
        new_out = _RE_ORD_WORD.sub(_ordinal, out)
        if new_out is not out:
            out = new_out
            has_digit = True

    if has_digit:
        # milyar, like milyon ('2 milyar 500000000' -> '2500000000' -> '2,5 milyar'; a non-round number stays whole)
        if " milyar " in out:
            out = _RE_MILYAR_MILYON.sub(_milyar_milyon_repl, out)
            out = _RE_MILYAR_NUM.sub(_milyar_num_repl, out)
        if len(out) >= 10 and _HAS_10_DIGITS.search(out) is not None:
            out = _RE_BIG_MILYAR.sub(_big_milyar_repl, out)
        # approximate numbers stay words, as TDK writes them ('üç beş kişi', 'iki üç saat', 'beş on dakika', 'bir bir anlattı')
        if _HAS_DIGIT_SPACE_DIGIT.search(out) is not None:
            out = _RE_APPROX.sub(_approx_repl, out)

    # decades before 'yıl': 'altmışlı yıllar' -> "60'lı yıllar", 'doksanlarda' stays (a lone suffixed word)
    if " yıl" in out and ("lı yıl" in out or "li yıl" in out or "lu yıl" in out or "lü yıl" in out):
        def _decade_repl(m):
            n = itn((m[1] + m[2]).strip()) if m[1] else str(_DECADE_VAL[m[2]])
            return f"{n}'{m[3]}" if n.isdigit() else m[0]

        new_out = _RE_DECADE.sub(_decade_repl, out)
        if new_out is not out:
            out = new_out
            has_digit = True

    # IBAN: TR and 24 digits in any grouping
    if has_digit and "TR" in out:
        out = _RE_IBAN.sub(_iban, out)
    return out
