"""Display fixes after ITN, from real use on the phone (24 Dec 2026):
'22 nokta 45' -> '22.45', '22 virgül 5' -> '22,5', 'saat 18 10' / '18 10 gibi' -> '18.10', '33000000' -> '33 milyon', 's 3' -> 'S3'."""
import re

SUF = r"((?:'[a-zçğıöşü]+)?)(?![\w'])"
AROUND = r"(?=\s+(?:gibi|civarı|civarında|civarları|sularında|sıralarında)\b)"
CLOCK = r"([01]?\d|2[0-3]) ([0-5]\d)"


def _million(m):
    n = int(m[1])
    if n < 10 ** 6 or n % 10 ** 5:
        return m[0]
    return f"{n // 10 ** 6}{f',{n // 10 ** 5 % 10}' if n % 10 ** 6 else ''} milyon{m[2][1:]}"


def _around(m):
    h, d = int(m[1]), int(m[2])
    return m[0] if 0 < d - h <= 10 else f"{m[1]}.{m[2]}"  # 'on beş yirmi gibi' is a range


def tidy(out, spoken):
    if "milyon" in spoken:
        out = re.sub(r"(?<![\w.,'])(\d{7,12})" + SUF, _million, out)
    if " nokta " in out or " virgül " in out:
        for w, s in (("nokta", "."), ("virgül", ",")):
            # 'bir virgül 28' -> '1,28': a lone 'bir' is a word for ITN, but before 'virgül <digits>' it is the number one
            out = re.sub(rf"(?<![\w.,'])(?<!\d )([Bb]ir) {w} (?=\d{{1,3}}(?![\w])(?! \d))", rf"1{s}", out)
            # the whole part may be any length: '1499 virgül 50' -> '1499,50' (was 1-3 digits only)
            out = re.sub(rf"(?<![\w.,'])(?<!\d )(\d{{1,12}}) {w} (?=\d{{1,3}}(?![\w])(?! \d))", rf"\1{s}", out)
    # a suffixed minute ends the time, so a number may follow ('saat 9 45'te 1247 lira' -> "saat 9.45'te 1247 lira")
    out = re.sub(r"\b(saat|saati) " + CLOCK + r"('[a-zçğıöşü]+)(?![\w'])", r"\1 \2.\3\4", out, flags=re.I)
    out = re.sub(r"\b(saat|saati) " + CLOCK + SUF + r"(?! \d)", r"\1 \2.\3\4", out, flags=re.I)
    out = re.sub(r"(?<![\d.,'] )(?<![\w.,'])" + CLOCK + AROUND, _around, out)
    return re.sub(r"(?<![\w.'])(?<!\b\w )([abcçdfghjklmnpqrsştvwxyz]) (\d{1,2})" + SUF + r"(?! \d| [a-zçğıöşü]\b)",
                  lambda m: m[0] if m[1] == "a" and int(m[2]) > 9 else f"{m[1].upper()}{m[2]}{m[3]}", out)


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


_WORDS = {0: "sıfır", 1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş", 6: "altı", 7: "yedi", 8: "sekiz", 9: "dokuz", 10: "on",
          15: "on beş", 20: "yirmi", 30: "otuz", 40: "kırk", 50: "elli", 60: "altmış"}
_APPROX = {(a, a + 1) for a in range(1, 9)} | {(a, a) for a in range(1, 10)} | {(3, 5), (5, 10), (10, 15), (15, 20), (10, 20),
           (20, 30), (30, 40), (40, 50), (50, 60)}
# idioms with number words: never digits ('yüz yüze' was '100 100'e')
_IDIOMS = re.compile(r"\b(yüz yüze|yedi düvel|dokuz doğur\w*|iki gözüm\w*|kırk yılda bir|yedi kat yerin|dört bir yan\w*|"
                     r"bir çırpıda|üç aşağı beş yukarı|iki dirhem bir çekirdek|kırk dereden su|yedisinden yetmişine|dört gözle|"
                     r"bir iki derken|iki ayağı bir pabuç\w*|tek tük)\b", re.I)
_JOIN = "\u2060"                                                           # word joiner: ITN sees one token, the text reads the same


def protect(text):
    """Before ITN: glue idioms into one token so number words in them stay words."""
    return _IDIOMS.sub(lambda m: m[0].replace(" ", _JOIN), text)


def restore(text):
    return text.replace(_JOIN, " ")


def _lone(m):
    return str(NUM_WORD[m[1].lower()])


def _ordinal(m):
    """'yirminci yüzyıl' -> '20. yüzyıl', '20 birinci' -> '21.', '100 onuncu' -> '110.'. 1-9 alone stay words ('birinci sıra')."""
    head, val = m[1], _ORD_ALL[m[2].lower()]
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
    digits = re.sub(r"\s", "", m[1])
    if len(digits) != 24:
        return m[0]
    s = "TR" + digits
    return " ".join(s[i:i + 4] for i in range(0, len(s), 4))


def asr_rules(out, itn):
    """Run after tidy(): lone bir / on / yüz / bin where the context makes them numbers, ranges, fractions, arithmetic,
    negatives, ordinals from 10 up, a suffixed percentage, milyar, IBAN. ``itn`` reads number words (itn_text)."""
    # lone stems: before an operator and a digit, after 'digit tire/bölü', after 'yüzde', before a month or a unit
    out = re.sub(_LONE + rf"(?= {_OP} \d)", _lone, out, flags=re.I)
    out = re.sub(rf"(?<=\d )(tire|bölü) (bir|on|yüz|bin)(?![\w'])", lambda m: f"{m[1]} {NUM_WORD[m[2]]}", out)
    out = re.sub(r"\b(yüzde) (on|yüz)(?![\w'])", lambda m: f"%{NUM_WORD[m[2]]}", out, flags=re.I)
    out = re.sub(_LONE + rf"(?= (?:{MONTHS})\b)", _lone, out, flags=re.I)
    out = re.sub(r"(?<![\w.,'])(on|yüz|bin)(?= (?:" + UNIT_WORDS + r")\b)", _lone, out, flags=re.I)
    # decimals made possible by the lone-stem rule ('10 virgül 75' -> '10,75')
    out = re.sub(r"(?<![\w.,'])(?<!\d )(\d{1,12}) virgül (?=\d{1,3}(?![\w])(?! \d))", r"\1,", out)
    # percentages
    out = re.sub(r"\byüzde (\d+(?:,\d+)?)", r"%\1", out, flags=re.I)
    out = re.sub(rf"\byüzde ((?:(?:{'|'.join(_NUM_STEMS)}) )*)({'|'.join(_NUM_STEMS)}){_PCT_SUF}(?![\w'])",
                 lambda m: _pct_suffix(m, itn), out, flags=re.I)
    # ranges, fractions, arithmetic between numbers
    out = re.sub(r"(%?\d+(?:,\d+)?) tire (%?\d+(?:,\d+)?)(?![\d,])", lambda m: f"{m[1]}-{m[2].lstrip('%') if m[1].startswith('%') else m[2]}", out)
    out = re.sub(r"(?<![\w.,/])(\d+) bölü (\d+)(?![\w.,/])", r"\1/\2", out)
    for w, s in (("artı", "+"), ("çarpı", "×"), ("eşittir", "=")):
        out = re.sub(rf"(?<=\d) {w} (?=\d)", f" {s} ", out)
    out = re.sub(r"(?<=\d) eksi (?=\d)(?=[^.]*[=+×])", " - ", out)          # '5 eksi 3' is a sum only next to another operator
    out = re.sub(r"(?<=[=+×-]) eksi (?=\d)", " -", out)
    out = re.sub(r"(?:(?<=^)|(?<=[\s(]))eksi (\d+(?:,\d+)?)(?= (?:derece|puan|kat|metre)\b|[.,]|$)", r"-\1", out, flags=re.I)
    # ordinals from 10 up: "21'inci" -> '21.', 'yirminci' -> '20.', '20 birinci' -> '21.'
    out = re.sub(r"(?<![\w.,'])(\d+)'(?:ıncı|inci|uncu|üncü|ncı|nci|ncu|ncü)(?![\w'])", lambda m: m[1] + "." if int(m[1]) >= 10 else m[0], out)
    out = re.sub(rf"(?<![\w.,'])(?:(\d+) )?({'|'.join(_ORD_ALL)})(?![\w'])", _ordinal, out, flags=re.I)
    # milyar, like milyon ('2 milyar 500000000' -> '2500000000' -> '2,5 milyar'; a non-round number stays whole)
    out = re.sub(r"(?<![\w.,'])(\d{1,3}) milyar (\d{1,3}) milyon\b",
                 lambda m: f"{m[1]},{int(m[2]) // 100} milyar" if int(m[2]) % 100 == 0 else m[0], out)
    out = re.sub(r"(?<![\w.,'])(\d{1,3}) milyar (\d{1,9})(?![\w.,'])(?! (?:milyon|bin)\b)",
                 lambda m: str(int(m[1]) * 10 ** 9 + int(m[2])), out)
    out = re.sub(r"(?<![\w.,'])(\d{10,13})" + SUF, lambda m: _big(m, "milyar", 10 ** 9), out)
    # approximate numbers stay words, as TDK writes them ('üç beş kişi', 'iki üç saat', 'beş on dakika', 'bir bir anlattı')
    out = re.sub(r"(?<![\w.,'/-] )(?<![\w.,'/-])(\d{1,2}) (\d{1,2})(?= [a-zçğıöşü])(?! \d)",
                 lambda m: f"{_WORDS[int(m[1])]} {_WORDS[int(m[2])]}" if (int(m[1]), int(m[2])) in _APPROX else m[0], out)
    # decades before 'yıl': 'altmışlı yıllar' -> "60'lı yıllar", 'doksanlarda' stays (a lone suffixed word)
    out = re.sub(rf"(?<![\w.,'])((?:(?:{'|'.join(_NUM_STEMS)}) )*)(on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin)(lı|li|lu|lü)(?= yıl)",
                 lambda m: (lambda n: f"{n}'{m[3]}" if n.isdigit() else m[0])(itn((m[1] + m[2]).strip()) if m[1] else str(
                     {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90,
                      "yüz": 100, "bin": 1000}[m[2]])), out)
    # IBAN: TR and 24 digits in any grouping
    out = re.sub(r"\bTR((?:\s*\d)+)", _iban, out)
    return out
