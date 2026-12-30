"""Inverse text normalization: spoken Turkish number words -> digits.

The balbal models are trained on words-only labels, so it writes numbers as words ('bin dokuz yüz doksan beş'). Two views:

- itn_text(text): display form (itn_words: the same over timed words). Each maximal run of number words becomes its spoken groups as numbers
  ('sıfır doksan kırk beş altmış yedi' -> '0 90 45 67', 'dokuz sıfır bir' -> '9 0 1', 'bin dokuz yüz doksan beş' -> '1995').
  A lone ambiguous word (bir, on, yüz, altı, bin) stays a word. Punctuation is kept: a run ends at a token that carries
  punctuation, which is re-attached after the digits; capitalised words match case-insensitively. A suffixed number
  word that continues a run takes the suffix after an apostrophe ('kırk dokuzdu' -> "49'du"); a suffixed word on its
  own is left alone. The rest of the text is unchanged.
  Then the number-writing conventions of Turkish call transcripts (0.6.4): a single suffixed number word is written with digits and an
  apostrophe ('saat ikide' -> "saat 2'de", 'beşten' -> "5'ten", 'ayın onunda' -> "ayın 10'unda", 'yirmi dördüne' -> "24'üne");
  possessive forms (dokuzu, yirmisinde) and the ambiguous stems bir / on / yüz / bin (biri, onu, ona) only after a time or date word, ordinals
  (ikinci), distributives (beşer) and the idiom 'ikide bir' stay words; a lone on / yüz / bin before a unit ('on gün', 'bin lira') or as the
  whole text became digits until 0.6.10; 'yüzde 20' -> '%20'; a half hour after a time word -> 'saat 8.30', "sabah 8.30'da".
- itn_digits(text): scoring form for already-normalized (lowercase, no punctuation) text. Numbers are spelled digit by
  digit ('doksan yüz yirmi üç' == 'dokuz sıfır bir iki üç' == '9 0 1 2 3'), removing the reading/grouping ambiguity of
  phone numbers and codes; digits already present are kept.

  0.6.5: a date read with digits splits from the year ('sıfır dokuz bin dokuz yüz altmış üç' -> '0 9 1963', 'yirmi üç dokuz bin dokuz yüz
  seksen' -> '23 9 1980'), and acronyms are joined: 2-3 spaced capitals ('T L' -> 'TL', 'E F T' -> 'EFT'; not next to a digit, not in a
  letter-by-letter spelling, never 'A Ş') and runs of letter names ('es em es' -> 'SMS', 'de ne es' -> 'DNS', 'be de de ka' -> 'BDDK') when
  they hold at least two unambiguous letter names (or three names with one).

  0.6.6: decades and centuries with a plural suffix keep the whole number ('bin sekiz yüzlerden' -> "1800'lerden", was '1008 yüzlerden';
  'bin dokuz yüz seksenlerde' -> "1980'lerde", 'iki binlerin' -> "2000'lerin").

  0.6.7: spoken e-mail addresses become written addresses ('burak nokta çelik at gmail nokta com' -> 'burak.celik@gmail.com'; see the
  e-mail section at the end).

  0.6.8: a proper noun with a case suffix gets its apostrophe (TDK): 'ahmetle' -> "Ahmet'le", 'nihatın' -> "Nihat'ın", 'ankarada' ->
  "Ankara'da". Names come from itn_names (Turkish given names and surnames, places, car models, companies) and are kept only where neither the
  name nor its inflected forms are ordinary words (no 'Pek'i', 'Gün'ler'); no dative after a person name (Sabriye, Habibe are names), no
  plural, a name that is itself listed is never split. In cased text the name takes its written form; in all-lowercase text it stays lowercase
  ("nihat'la").

  0.6.9: Volkswagen model and engine names as the maker writes them: 'ay di 7' -> 'ID.7', 'TSİ' -> 'TSI', 'E T S İ' -> 'eTSI',
  'bir buçuk TSI' -> '1.5 TSI'.

  0.6.10: a lone on / yüz / bin that is the whole text stays a word again ('On.' -> 'On.', as in 0.6.3; 0.6.4 wrote '10.').
  Before a unit it is still digits.

  0.6.12: decimals and dates.
  - Engine sizes: two single digits next to an engine word, after a car model or 'model', or in a sentence that already has one, are a
    decimal ('Golf bir beş TSI' -> 'Golf 1.5 TSI', was '1 5 TSI'; 'Taigo bir sıfır mı bir beş mi' -> 'Taigo 1.0 mı 1.5 mi'). 'bir nokta beş' -> '1.5'
    and 'bir virgül beş' -> '1,5' anywhere.
  - A 'milyon' with no number before it stays a word ('yarım milyon', was 'yarım 1000000'); 'bir buçuk milyon' -> '1,5 milyon'.
  - After 'sıfır', a digit before 'bin' splits off only before a 18xx / 19xx year ('sıfır iki bin dokuz yüz seksen' -> '02 1980'), so a 20xx
    year stays whole ('sıfır iki bin beş' -> '0 2005', was '0 2 1005').
  - After a day, 'on iki bin <0-99>' is month 10 and a 20xx year ('yirmi üç on iki bin altı' -> '23 10 2006', was '23 12006'), unless a
    unit follows ('on iki bin lira').
  - In a date that ends in a 19xx / 20xx year, a 0 joins the digit after it ('sıfır beş sıfır yedi bin dokuz yüz doksan beş' ->
    '05 07 1995', was '0 5 0 7 1995').
  0.6.13: 'çift' and zeros in digit sequences.
  - 'çift' + a digit word is that digit twice: 'çift sıfır' -> '00' ('555 0 20 çift 0 92' -> '555 020 00 92'), 'çift beş üç' -> '55 3'.
    'çift' without a digit after it ('çift kişilik') stays, and so does 'çift beş' with no other number around it.
  - Outside dates, a lone 0 joins the group of 2-3 digits after it ('0 532 123 45 67' -> '0532 123 45 67'), and a chain of '0 <digit>'
    pairs joins when it ends the run or a longer group follows ('15 0 9 99' -> '15 09 99', '22 0 0' -> '22 00'); digit-by-digit
    dictation ('8 0 3 0 0 3 3') and a 0 before a year ('0 2005') stay as they are.
  0.6.14: phone numbers with a country code.
  - 'artı' right before a phone-like number is '+' ('artı doksan beş yüz otuz iki ...' -> '+90 532 ...'); after a number it stays a word
    ('2 artı 2'), and so it does before a lone small number ('artı 2 tane daha').
  - After 'artı' or 'ülke kodu', 'doksan <digit> yüz ...' is Turkey's 90 and a 3-digit operator / area code ('artı doksan beş yüz on beş'
    -> '+90 515', was '95 115'). Elsewhere 'doksan beş yüz on beş' is still 95 115.

  0.6.15: numbers read in pieces with commas, zeros before a last digit.
  - Number runs separated only by commas are one number read in pieces. In such a chain a lone bir / on / yüz / altı / bin is a number too
    ('altı, bir, dokuz, sekiz' -> '6, 1, 9, 8', was 'altı, bir, 9, 8'; 'on iki, on, bin dokuz yüz seksen beş' -> '12, 10, 1985'), and a piece of
    2-4 digits read one by one is one group ('sıfır beş beş dokuz, üç dört üç' -> '0559, 343', 'artı dokuz sıfır, beş üç iki' -> '+90, 532').
    A chain with no number other than lone ambiguous words stays as it is ('bir, bir şey').
  - 'çift' followed by a comma still doubles the next digit ('çift, sıfır beş' -> '005').
  - Zeros before the last single digit of a run are one group: 'sıfır sıfır dört' -> '004' (was '0 04'), 'çift sıfır yedi' -> '007' (was '00 7');
    not after a single digit, so digit-by-digit dictation stays.

Known ambiguity: 'doksan bir' for a spoken 'doksan, bir' reads as 91.
"""
import re

UNIT = dict(bir=1, iki=2, üç=3, dört=4, beş=5, altı=6, yedi=7, sekiz=8, dokuz=9)
TENS = dict(on=10, yirmi=20, otuz=30, kırk=40, elli=50, altmış=60, yetmiş=70, seksen=80, doksan=90)
NUM = set(UNIT) | set(TENS) | {'sıfır', 'yüz', 'bin', 'milyon'}
AMBIG = {'bir', 'on', 'yüz', 'altı', 'bin'}


def parse(words, after=''):
    """Number words -> list of numbers (as digit strings), splitting where the grammar cannot continue.
    Date splits: 'sıfır dokuz bin dokuz yüz ...' -> 0 9 19.. (a digit read after sıfır does not multiply a following bin; 0.6.12: 'iki'
    only before a 18xx / 19xx year, so 'sıfır iki bin beş' -> 0 2005), and in a run that already holds a number, '<n> bin dokuz yüz ...'
    -> n 19.. (day / month before a 19xx year: 'yirmi üç dokuz bin dokuz yüz seksen'); 0.6.12: after a day, 'on iki bin <0-99>' -> 10 20..
    (month 10 before a 20xx year) unless `after` (the word after the run) is a unit."""
    out, hi, lo, place = [], 0, 0, None   # place = smallest place filled in the open number (None = no open number)

    def close():
        nonlocal hi, lo, place
        if place is not None: out.append(str(hi + lo))
        hi, lo, place = 0, 0, None
    for k, w in enumerate(words):
        nxt = words[k + 1] if k + 1 < len(words) else ''
        if w == 'sıfır': close(); out.append('0'); continue
        if w in UNIT:
            if k > 0 and words[k - 1] == 'sıfır' and nxt == 'bin' and (w != 'iki' or words[k + 2:k + 4] in (['dokuz', 'yüz'], ['sekiz', 'yüz'])):
                close(); out.append(str(UNIT[w])); continue
            if place is not None and place > 1: lo += UNIT[w]; place = 1
            else: close(); lo, place = UNIT[w], 1
        elif w in TENS:
            if place is not None and place > 10: lo += TENS[w]; place = 10
            else: close(); lo, place = TENS[w], 10
        elif w == 'yüz':
            if place == 1 and lo < 10: lo *= 100; place = 100
            elif place is not None and place > 100: lo += 100; place = 100
            else: close(); lo, place = 100, 100
        elif w == 'bin':
            year = out and hi == 0 and place is not None and lo < 100 and words[k + 1:k + 3] == ['dokuz', 'yüz']
            if (out and out[-1].isdigit() and int(out[-1]) <= 31 and hi == 0 and place == 1 and lo == 12 and words[k - 2:k] == ['on', 'iki']
                    and not any(x in ('yüz', 'bin', 'milyon') for x in words[k + 1:]) and after not in UNITW):
                out.append('10'); hi, lo, place = 2000, 0, 1000; continue                  # 0.6.12: day + 'on iki bin altı' -> 10 2006
            if place is not None and place < 1000 and not year: hi, lo, place = hi + (lo or 1)*1000, 0, 1000
            else: close(); hi, place = 1000, 1000
        elif w == 'milyon':
            if place is not None and place < 10**6: hi, lo, place = (hi + lo or 1)*10**6, 0, 10**6
            else: close(); hi, place = 10**6, 10**6
    close(); return out


_DIGIT_BOUNDARY = re.compile(r'(?<=\d)(?=\D)|(?<=\D)(?=\d)')
_HAS_DIGIT = re.compile(r'\d')
_SPLIT_RE = re.compile(r'^(\W*)(.*?)(\W*)$', re.S)


def itn_digits(text):
    """Normalized text -> number runs spelled digit by digit (for WER on numbers)."""
    toks = (_DIGIT_BOUNDARY.sub(' ', text) if _HAS_DIGIT.search(text) is not None else text).split()
    res, i = [], 0
    while i < len(toks):
        if toks[i] in NUM or toks[i].isdigit():
            j = i
            while j < len(toks) and (toks[j] in NUM or toks[j].isdigit()): j += 1
            run = toks[i:j]
            if len(run) == 1 and run[0] in AMBIG: res.append(run[0])
            else:
                buf, words = [], []
                for t in run:
                    if t.isdigit(): buf += parse(words) + [t]; words = []
                    else: words.append(t)
                buf += parse(words); res += list(''.join(buf))
            i = j
        else: res.append(toks[i]); i += 1
    return ' '.join(res)


def low(w):
    if not w or w.islower():
        return w
    if 'İ' in w or 'I' in w:
        w = w.replace('İ', 'i').replace('I', 'ı')
    return w.lower()


def _split(tok):
    if tok and tok[0].isalnum() and tok[-1].isalnum():
        return '', tok, ''
    m = _SPLIT_RE.match(tok); return m.group(1), m.group(2), m.group(3)


def itn_text(text):
    """Model output -> the same text with spoken number runs written as numbers."""
    return ' '.join(tok for tok, _, _ in _itn_runs(text.split()))


def itn_words(words):
    """itn_text over timed words [{'word', 'start', 'end'(, 'confidence')}]: a number run becomes one entry spanning its words (with
    the lowest confidence of them)."""
    out = []
    for tok, i, j in _itn_runs([w['word'] for w in words]):
        w = dict(words[i], word=tok, end=words[j - 1]['end'])
        if j - i > 1 and 'confidence' in w: w['confidence'] = min(x['confidence'] for x in words[i:j])
        out.append(w)
    return out


def _itn_runs(toks):
    """Tokens -> [(output token, first input index, end input index)]: spoken e-mail addresses (email_spans, 0.6.7) first, then on the text
    between them number runs, the writing conventions (_conventions) and letter runs (_letters)."""
    emails = email_spans(toks)
    if not emails:
        out = _letters(_conventions(_number_runs(toks)))
    else:
        out, a = [], 0
        for s, e, tok in emails + [(len(toks), len(toks), None)]:
            out += [(t, i + a, j + a) for t, i, j in _letters(_conventions(_number_runs(toks[a:s])))]
            if tok is not None: out.append((tok, s, e))
            a = e
    cased = any(not t.islower() and any(c.isupper() for c in t) for t in toks)
    out = [(_proper(t, cased) if j - i == 1 and t == toks[i] else t, i, j) for t, i, j in out]   # 0.6.8: untouched tokens only
    return _car_models(out)                                                                         # 0.6.9


VAL = {**UNIT, **TENS, 'yüz': 100, 'bin': 1000}
STEMS = sorted({**{w: w for w in VAL}, 'dörd': 'dört'}.items(), key=lambda kv: -len(kv[0]))   # longest first; dörd = softened dört
CASE = {'de', 'da', 'te', 'ta', 'e', 'a', 'ye', 'ya', 'den', 'dan', 'ten', 'tan'}
POSS = {'i', 'ı', 'u', 'ü', 'si', 'sı', 'su', 'sü', 'yi', 'yı', 'yu', 'yü'} | {
    p + c for p in ('i', 'ı', 'u', 'ü', 'si', 'sı', 'su', 'sü') for c in ('nde', 'nda', 'ne', 'na', 'ni', 'nı', 'nu', 'nü', 'nden', 'ndan')}
STEM_AMBIG = {'bir', 'on', 'yüz', 'bin'}                       # biri, onu, ona, onda, yüzü, bini: pronoun / noun readings
CTX_STRONG = {'saat', 'saati', 'ayın'}                          # context that makes those stems numbers
CTX = CTX_STRONG | {'sabah', 'akşam', 'öğlen', 'öğle', 'öğleden', 'gece', 'tarih', 'tarihi', 'tarihinde', 'günü'}
TIME = {'saat', 'sabah', 'akşam', 'öğlen', 'öğle', 'öğleden', 'sonra', 'gece', 'yarın', 'bugün'}
UNITW = {'gün', 'günde', 'günü', 'gündür', 'saat', 'saattir', 'dakika', 'dakikada', 'dakikadır', 'saniye', 'yaşında', 'yaş', 'yaşındayım', 'lira',
         'tl', 'liralık', 'lirası', 'lirasını', 'tane', 'kişi', 'kişiyiz', 'ay', 'aydır', 'yıl', 'yıldır', 'sene', 'senedir', 'hafta', 'haftadır',
         'kilo', 'metre', 'adet', 'kere', 'defa', 'sefer', 'kat', 'numara', 'puan', 'dolar', 'euro', 'avro', 'gb', 'mb', 'taksit', 'ile', 'bin', 'milyon'}
LONE = {'on': 10, 'yüz': 100, 'bin': 1000}
BUCUK = {'buçuk': '', 'buçukta': "'da", 'buçuğa': "'a", 'buçuktan': "'dan"}


_SUFFIXED_MAP = {}
for _st, _w in STEMS:
    _val, _slen = VAL[_w], len(_st)
    for _suf in CASE:
        _SUFFIXED_MAP.setdefault(_st + _suf, (_val, _slen, 'case', _w))
    for _suf in POSS:
        _SUFFIXED_MAP.setdefault(_st + _suf, (_val, _slen, 'poss', _w))


def _suffixed(core):
    """'dördüne' -> (4, 'üne', 'poss', 'dört'); None unless a number stem plus a case / possessive suffix."""
    hit = _SUFFIXED_MAP.get(low(core))
    if hit is None:
        return None
    val, slen, kind, w = hit
    return val, core[slen:], kind, w


def _conventions(runs):
    """Number-writing conventions over the (token, i, j) runs; merged entries span both inputs (itn_words keeps the timing)."""
    n = len(runs)
    if not n:
        return []
    parsed = []
    append_p = parsed.append
    for tok, _, _ in runs:
        if tok and tok[0].isalnum() and tok[-1].isalnum():
            append_p(('', tok, '', tok if tok.islower() else low(tok)))
        else:
            pre, core, post = _split(tok)
            append_p((pre, core, post, core if (core and core.islower()) else low(core)))
    out = []
    append_o = out.append
    suffixed_get = _SUFFIXED_MAP.get
    pp = pc = ppost = prev = ''
    has_out = False
    for k in range(n):
        tok, i, j = runs[k]
        pre, core, post, lc = parsed[k]
        attached = has_out and not ppost and not pre   # previous token ends without punctuation
        nxt = parsed[k + 1][3] if k + 1 < n else ''
        if core and core[0].isdigit() and core.isdigit() and prev == 'yüzde' and attached:       # yüzde 20 -> %20
            new_tok = f'{pp}%{core}{post}'
            out[-1] = (new_tok, out[-1][1], j)
            pp, pc, ppost = _split(new_tok); prev = low(pc)
            continue
        if lc in BUCUK and prev.isdigit() and attached and int(prev) <= 24 and len(out) >= 2 and low(_split(out[-2][0])[1]) in TIME:
            new_tok = f'{pp}{prev}.30{BUCUK[lc]}{post}'
            out[-1] = (new_tok, out[-1][1], j)
            pp, pc, ppost = _split(new_tok); prev = low(pc)
            continue                # saat 8 buçukta -> saat 8.30'da
        if (lc == 'milyon' or lc == 'milyar') and prev == 'buçuk' and attached and not pre and len(out) >= 2:   # 0.6.12: bir buçuk milyon -> 1,5 milyon
            p2, c2, q2 = _split(out[-2][0]); l2 = low(c2)
            if not q2 and (l2 in UNIT or (l2.isdigit() and l2 != '0')):
                new_tok = f'{p2}{UNIT.get(l2) or int(l2)},5 {core}{post}'
                out[-2:] = [(new_tok, out[-2][1], j)]
                pp, pc, ppost = _split(new_tok); prev = low(pc)
                continue
        hit = None if (pre or j - i > 1 or (lc == 'ikide' and nxt == 'bir')) else suffixed_get(lc)
        if hit is not None:
            v, slen, kind, w = hit
            suf = core[slen:]
            if prev.isdigit() and attached and int(prev) >= 10 and int(prev) % 10 == 0 and v < 10:   # '20 dördüne' -> 24'üne
                new_tok = f"{pp}{int(prev) + v}'{suf}{post}"
                out[-1] = (new_tok, out[-1][1], j)
                pp, pc, ppost = _split(new_tok); prev = low(pc)
                continue
            ctx = prev in (CTX_STRONG if w in STEM_AMBIG else CTX) or (prev.isdigit() and attached)
            if (kind == 'case' and w not in STEM_AMBIG) or ctx:
                new_tok = f"{v}'{suf}{post}"
                append_o((new_tok, i, j))
                pp, pc, ppost = _split(new_tok); prev = low(pc); has_out = True
                continue
        if lc in LONE and not pre and not prev.isdigit() and not (len(prev) == 1 and prev.isalpha()) and nxt in UNITW:   # on gün -> 10 gün; 'x bin lira' stays; 0.6.10: a lone 'On.' stays a word
            val_str = str(LONE[lc])
            append_o((f'{val_str}{post}', i, j))
            pp, pc, ppost, prev = '', val_str, post, val_str; has_out = True
            continue
        append_o((tok, i, j))
        pp, pc, ppost, prev = pre, core, post, lc; has_out = True
    return out


# Letter runs (0.6.5). The models write an acronym as spaced capitals ('T L', 'E F T') or as letter names ('es em es', 'be de de ka').
TR = {'be': 'B', 'ce': 'C', 'çe': 'Ç', 'de': 'D', 'fe': 'F', 'ge': 'G', 'ğe': 'Ğ', 'he': 'H', 'je': 'J', 'ka': 'K', 'ke': 'K', 'le': 'L', 'me': 'M',
      'ne': 'N', 'pe': 'P', 're': 'R', 'se': 'S', 'şe': 'Ş', 'te': 'T', 've': 'V', 'ye': 'Y', 'ze': 'Z', 'a': 'A', 'e': 'E', 'ı': 'I', 'i': 'İ',
      'o': 'O', 'ö': 'Ö', 'u': 'U', 'ü': 'Ü'}
EN = {'es': 'S', 'em': 'M', 'en': 'N', 'el': 'L', 'ef': 'F', 'pi': 'P', 'ti': 'T', 'di': 'D', 'ey': 'A', 'ay': 'I', 'bi': 'B', 'kyu': 'Q', 'vi': 'V'}
NAME = {**TR, **EN}
STRONG = {'be', 'ce', 'çe', 'ge', 'je', 'ka', 'ke', 'le', 'me', 'pe', 're', 'se', 'şe', 'te', 'fe', 'ze', 'es', 'em', 'ef', 'pi', 'ti', 'di', 'ey', 'kyu'}
EDGE = {'ve', 'ki', 'o', 'a', 'e', 'en', 'el', 'ay', 'bi', 'he', 'ye', 'ı', 'i', 'u', 'ü', 'ö'}
CAP = re.compile(r'^[A-ZÇĞİÖŞÜ]$')
_CAP_CHARS = frozenset('ABCDEFGHIJKLMNOPQRSTUVWXYZÇĞİÖŞÜ')
_isnum = lambda c: bool(c) and c.replace(' ', '').isdigit()   # a number run token can hold spaces ('0 532')


def _spelling_cores(cores):
    run = 0
    n = len(cores)
    for x, c in enumerate(cores):
        if c in _CAP_CHARS:
            run += 1
            if run >= 4: return True
            if x + 1 < n and _isnum(cores[x + 1]): return True
        else: run = 0
    return False


def _spelling(runs):
    """True when the text spells something letter by letter: a spaced-capital run of >= 4, or a single capital next to a digit token."""
    return _spelling_cores([_split(t)[1] for t, _, _ in runs])


def _letters(runs):
    """[(token, i, j)] -> same with letter runs joined (spans merged)."""
    n = len(runs)
    if not n:
        return []
    splits = [
        ('', t, '') if (t and t[0].isalnum() and t[-1].isalnum()) else _split(t)
        for t, _, _ in runs
    ]
    spell = None
    out, k = [], 0
    append_o = out.append
    while k < n:
        pre, core, post = splits[k]
        # L1 spaced capitals
        if len(core) == 1 and core in _CAP_CHARS and not post and k + 1 < n:
            if spell is None:
                spell = _spelling_cores([c for _, c, _ in splits])
            m = k
            while m + 1 < n:
                p0, c1, p1 = splits[m + 1]
                if p0 or c1 not in _CAP_CHARS: break
                m += 1
                if p1: break
            if 1 <= m - k <= 2 and not spell:
                joined = ''.join(splits[x][1] for x in range(k, m + 1))
                if joined != 'AŞ' and not (m + 1 < n and _isnum(splits[m + 1][1])):
                    append_o((pre + joined + splits[m][2], runs[k][1], runs[m][2])); k = m + 1; continue
        # L2 letter names (all keys in NAME have length <= 3)
        if not pre and len(core) <= 3 and (core if core.islower() else low(core)) in NAME:
            m = k
            while m + 1 < n and not splits[m][2]:
                p0, c1, _ = splits[m + 1]
                if p0 or len(c1) > 3 or (c1 if c1.islower() else low(c1)) not in NAME: break
                m += 1
            lws = [low(splits[x][1]) for x in range(k, m + 1)]
            a, b = 0, m - k
            while a < b and lws[a] in EDGE: a += 1
            while b > a and lws[b] in EDGE: b -= 1

            def _ok(lo, hi):
                length = hi - lo + 1
                if length < 2:
                    return False
                strong = sum(lws[x] in STRONG for x in range(lo, hi + 1))
                return strong >= 2 or (length >= 3 and strong >= 1)

            if _ok(a, b):   # v2: a de / ne at either edge is dropped when the rest still qualifies ('ne es em es' -> ne SMS; 'de ne es' -> DNS)
                while lws[a] in ('de', 'ne') and _ok(a + 1, b): a += 1
                while lws[b] in ('de', 'ne') and _ok(a, b - 1): b -= 1
                ra, rb = k + a, k + b
                out.extend(runs[k:ra])
                append_o((''.join(NAME[lws[x]] for x in range(a, b + 1)) + splits[rb][2], runs[ra][1], runs[rb][2]))
                out.extend(runs[rb + 1:m + 1]); k = m + 1; continue
        append_o(runs[k]); k += 1
    return out


# Suffix on the last word of a number run: up to 4 letters ('kırk dokuzdu' -> 49'du), or a plural -ler/-lar with up to 5 more
# (0.6.6: 'bin sekiz yüzlerden' -> 1800'lerden, 'bin dokuz yüz seksenlerde' -> 1980'lerde); -lerce/-larca stays a word ('on binlerce').
SUFFIX = re.compile(r'[a-zçğıöşü]{1,4}|l[ae]r(?!c[ae])[a-zçğıöşü]{0,5}')


DIGITW = {'sıfır': '0', **{w: str(v) for w, v in UNIT.items()}}
_CIFT_WORDS = ('çift', 'cift')
_NUM_BY_FIRST: dict = {}
for _nw in sorted(NUM, key=len, reverse=True):
    _NUM_BY_FIRST.setdefault(_nw[0], []).append(_nw)
_DIGITW_BY_FIRST: dict = {}
for _dw in DIGITW:
    _DIGITW_BY_FIRST.setdefault(_dw[0], []).append(_dw)


def _digit_word_low(lc):
    if lc in DIGITW:
        return lc
    if not lc:
        return None
    cands = _DIGITW_BY_FIRST.get(lc[0])
    if not cands:
        return None
    for d in cands:
        if lc.startswith(d) and SUFFIX.fullmatch(lc[len(d):]):
            return d
    return None


def _digit_word(c):
    """A digit word, bare or with a suffix ('sıfırlı' -> 'sıfır'), else None."""
    return _digit_word_low(low(c))


def _cift(toks, j):
    """0.6.13: 'çift' at toks[j] directly followed by a digit word (no punctuation between) -> that digit word, else None."""
    p0, c, p1 = _split(toks[j])
    if low(c) not in _CIFT_WORDS or p1 not in ('', ',') or j + 1 >= len(toks): return None   # 0.6.15: 'çift, sıfır' = 'çift sıfır'
    q0, d, _ = _split(toks[j + 1])
    return None if q0 else _digit_word(d)


def _number_runs(toks):
    """Tokens -> [(output token, first input index, end input index)] for maximal number-word runs (the 0.6.3 ITN).
    0.6.13: 'çift' + a digit word inside a run is that digit twice ('çift sıfır' -> 00); a run may start with 'çift sıfır', or with 'çift'
    + another digit when a number word follows ('çift beş üç' -> 55 3), but not with 'çift beş' alone."""
    n_toks = len(toks)
    if not n_toks:
        return []
    pres = [''] * n_toks
    cores = [''] * n_toks
    posts = [''] * n_toks
    lows = [''] * n_toks
    for idx, t in enumerate(toks):
        if t and t[0].isalnum() and t[-1].isalnum():
            cores[idx] = t
            lows[idx] = t if t.islower() else low(t)
        else:
            p, c, q = _split(t)
            pres[idx], cores[idx], posts[idx] = p, c, q
            lows[idx] = c if (c and c.islower()) else low(c)

    def _cift_at(j):
        if lows[j] not in _CIFT_WORDS or posts[j] not in ('', ',') or j + 1 >= n_toks:
            return None
        if pres[j + 1]:
            return None
        return _digit_word_low(lows[j + 1])

    out, i, num, amb = [], 0, set(), set()   # num / amb: indexes in out of number runs / lone ambiguous number words (0.6.15)
    while i < n_toks:
        lc = lows[i]
        if lc not in NUM:
            if lc not in _CIFT_WORDS:
                out.append((toks[i], i, i + 1)); i += 1; continue
            d0 = _cift_at(i)
            start = d0 is not None and (d0 == 'sıfır' or (i + 2 < n_toks and lows[i + 2] in NUM and not posts[i + 1]))
            if not start:
                out.append((toks[i], i, i + 1)); i += 1; continue
        else:
            start = False
        pre = pres[i]
        j, words, last_post = i, [], ''
        while j < n_toks:
            p0, c, p1, lj = pres[j], cores[j], posts[j], lows[j]
            if lj in _CIFT_WORDS and _cift_at(j) is not None and (j > i or start) and not (p0 and j > i):   # 0.6.13
                words.append('çift'); j += 1; continue
            if lj not in NUM and j > i and not p0:   # suffixed last number word continuing a run: 'kırk dokuzdu' -> 49'du
                w = None
                if lj:
                    cands = _NUM_BY_FIRST.get(lj[0])
                    if cands:
                        for cand in cands:
                            if lj.startswith(cand) and SUFFIX.fullmatch(lj[len(cand):]):
                                w = cand
                                break
                if w: words.append(w); j += 1; last_post = "'" + c[len(w):] + p1
                break
            if lj not in NUM or (p0 and j > i): break
            words.append(lj); j += 1; last_post = p1
            if p1: break
        if (len(words) == 1 and words[0] in AMBIG) or words[0] == 'milyon':   # 0.6.12: a milyon with no number before it stays a word
            out.append((toks[i], i, i + 1)); i += 1
            if len(words) == 1 and words[0] in AMBIG and j == i: amb.add(len(out) - 1)
            continue
        after = lows[j] if j < n_toks else ''
        if i >= 1:
            a, a1 = lows[i - 1], posts[i - 1]
            p_ok = not a1 and not pre
            before = lows[i - 2] if i >= 2 else ''
            plus = a == 'artı' and p_ok and not (before in NUM or before.isdigit())
            cc = plus or (a in ('kodu', 'kodum') and before == 'ülke' and p_ok)
        else:
            plus = cc = False
        groups = _groups(words, after, cc)
        tok = pre + ' '.join(groups) + last_post
        more = len(groups[0]) >= 2 and j < n_toks and (lows[j] in NUM or cores[j].isdigit())   # 'artı doksan, beş yüz'
        if plus and (len(groups) >= 2 or more or (i >= 2 and lows[i - 2] in KODU)) and out and out[-1][1] == i - 1:
            out[-1] = (pres[i - 1] + '+' + tok, i - 1, j)          # 0.6.14: 'artı doksan ...' -> +90 ...
        else: out.append((tok, i, j))
        num.add(len(out) - 1)
        i = j
    return _comma_chains(out, num, amb) if num else out


AMBVAL = dict(bir='1', on='10', yüz='100', altı='6', bin='1000')
_GROUPS = re.compile(r'^\d+( \d+)*$')


def _comma_chains(out, num, amb):
    """0.6.15: number runs separated only by commas ('sıfır seksen bir, yedi yüz elli altı, beş yüz seksen iki') are one spoken number read
    in pieces. In such a chain (two or more pieces, at least one of them a number that is not a lone ambiguous word) a lone bir / on / yüz /
    altı / bin is a number too ('altı, bir, dokuz, sekiz' -> '6, 1, 9, 8'; 'on iki, on, bin dokuz yüz seksen beş' -> '12, 10, 1985'), and a
    piece of 2-4 digits read one by one is one group ('sıfır beş beş dokuz, üç dört üç' -> '0559, 343'; a longer one stays spaced)."""
    k = 0
    while k < len(out):
        if k not in num and k not in amb: k += 1; continue
        m = k
        while m + 1 < len(out) and (m + 1 in num or m + 1 in amb) and _split(out[m][0])[2] == ',' and not _split(out[m + 1][0])[0]: m += 1
        if m > k and any(x in num for x in range(k, m + 1)):
            for x in range(k, m + 1):
                tok, i, j = out[x]; pre, core, post = _split(tok)
                if x in amb: out[x] = (pre + AMBVAL[low(core)] + post, i, j)
                elif _GROUPS.match(core) and 2 <= len(core.split()) <= 4 and all(len(g) == 1 for g in core.split()): out[x] = (pre + core.replace(' ', '') + post, i, j)
        k = m + 1
    return out


KODU = {'kodu', 'kod', 'kodum', 'kodumuz', 'kodunu'}


def _country_code(toks, i):
    """0.6.14: (plus, cc) for the number run starting at toks[i]. plus: 'artı' right before it, not after a number ('2 artı 2' stays), so the
    run is written +<digits> when it looks like a phone number. cc: the run follows 'artı' or 'ülke kodu', where 'doksan <digit> yüz ...'
    is Turkey's 90 and an operator / area code ('artı doksan beş yüz on beş' -> +90 515, not 95 115)."""
    if i < 1: return False, False
    a0, a, a1 = _split(toks[i - 1]); a = low(a)
    p_ok = not a1 and not _split(toks[i])[0]
    before = low(_split(toks[i - 2])[1]) if i >= 2 else ''
    plus = a == 'artı' and p_ok and not (before in NUM or before.isdigit())
    return plus, plus or (a in ('kodu', 'kodum') and before == 'ülke' and p_ok)


def _groups(words, after, cc=False):
    """Number words of one run -> written groups: parse() between 'çift' pairs (0.6.13), then dates (_date_groups) or zero joins (_zero_join).
    0.6.14: cc (a country code position) splits 'doksan <digit> yüz' as 90 + <digit> yüz."""
    nums, seg, k = [], [], 0
    if cc and len(words) >= 3 and words[0] == 'doksan' and words[1] in UNIT and words[2] == 'yüz': nums, k = ['90'], 1
    while k < len(words):
        if words[k] == 'çift':
            if seg: nums += parse(seg); seg = []
            nums.append(DIGITW[words[k + 1]] * 2); k += 2
        else: seg.append(words[k]); k += 1
    if seg: nums += parse(seg, after)
    return _zero_join(_date_groups(nums))


def _is_year(x):
    return len(x) == 4 and x.isdigit() and 1900 <= int(x) <= 2099


def _zero_join(nums):
    """0.6.13: in a digit sequence that is not a date (no 19xx / 20xx year at the end), a lone 0 joins the group of 2-3 digits after it, as
    phone and account numbers are written: 555 0 20 00 92 -> 555 020 00 92, 0 532 123 45 67 -> 0532 123 45 67. A chain of '0 <digit>' pairs
    joins only when it ends the run or a longer group follows (22 0 0 -> 22 00, 15 0 9 99 -> 15 09 99, 0 1 0 1 99 -> 01 01 99), so
    digit-by-digit dictation stays as it is (8 0 3 0 0 3 3). A year keeps its 0 apart (0 2005)."""
    n = len(nums)
    if n < 2 or _is_year(nums[-1]): return nums
    out, k = [], 0
    while k < n:
        if nums[k] == '0' and k + 1 < n and nums[k + 1].isdigit() and 2 <= len(nums[k + 1]) <= 3:
            out.append('0' + nums[k + 1]); k += 2; continue
        m = k
        while m + 1 < n and nums[m] == '0' and len(nums[m + 1]) == 1 and nums[m + 1].isdigit(): m += 2
        if m > k and (m == n or len(nums[m]) > 1):
            out += ['0' + nums[x + 1] for x in range(k, m, 2)]; k = m; continue
        out.append(nums[k]); k += 1
    if len(out) >= 2 and (len(out) == 2 or len(out[-3]) > 1) and (out[-2:-1] == ['00'] and len(out[-1]) == 1 or out[-2:-1] == ['0'] and len(out[-1]) == 2 and out[-1][0] == '0'):
        out[-2:] = [out[-2] + out[-1]]       # 0.6.15: run-final zeros + one digit: 'sıfır sıfır dört' -> 004, 'çift sıfır yedi' -> 007 (not after a single digit)
    return out


def _date_groups(nums):
    """0.6.12: in a date (at most a day and a month before a 19xx / 20xx year) a 0 joins the digit after it: 0 5 0 7 1995 -> 05 07 1995."""
    if len(nums) < 3 or not (len(nums[-1]) == 4 and 1900 <= int(nums[-1]) <= 2099): return nums
    head, k = [], 0
    while k < len(nums) - 1:
        if nums[k] == '0' and k + 2 < len(nums) and len(nums[k + 1]) == 1: head.append('0' + nums[k + 1]); k += 2
        else: head.append(nums[k]); k += 1
    if len(head) < len(nums) - 1 and len(head) <= 2 and '0' not in head and all(int(x) <= 31 for x in head): return head + nums[-1:]
    return nums


# ---- e-mail addresses (0.6.7) ----
# Spoken e-mail addresses -> written addresses (2026-11-21, balbal 0.6.7).
#
# Model output spells addresses the way people say them: 'burak nokta çelik at live nokta com', 'mega alt tire ufuk bin dokuz yüz doksan beş
# et yandex nokta com', city-name spelling 'Edirne Rize Denizli ... at superonline nokta com', letter runs 'T R'. This pass rewrites such a span
# as one token 'burak.celik@live.com'. It fires only on 'at' / 'et' / '@' followed by a domain of >= 2 parts joined by 'nokta' whose last part is a
# known top-level domain, so ordinary sentences ('at', 'et' as Turkish words) are left alone.
#
# Local part (before at): tokens back from 'at' while they are connectors (nokta, tire, alt tire, alt çizgi), letters / letter names, city-name
# spelling, number words, or plain words (at most 3, stopping at punctuation or a stop word such as 'adresim'). Pieces: connectors -> . - _,
# a run of >= 2 city names -> their initials (Turkish spelling alphabet), number-word runs -> digits, single letters as is; everything lower-cased
# and folded to ASCII (ç->c, ğ->g, ı->i, ö->o, ş->s, ü->u), as addresses are written.
CITY = {'adana': 'a', 'bursa': 'b', 'ceyhan': 'c', 'çanakkale': 'c', 'denizli': 'd', 'edirne': 'e', 'fatsa': 'f', 'giresun': 'g', 'hatay': 'h',
        'ısparta': 'i', 'isparta': 'i', 'izmir': 'i', 'jandarma': 'j', 'kars': 'k', 'lüleburgaz': 'l', 'muş': 'm', 'niğde': 'n', 'ordu': 'o',
        'ödemiş': 'o', 'polatlı': 'p', 'rize': 'r', 'sinop': 's', 'şırnak': 's', 'tokat': 't', 'uşak': 'u', 'ünye': 'u', 'van': 'v',
        'yozgat': 'y', 'zonguldak': 'z', 'ankara': 'a', 'antalya': 'a', 'istanbul': 'i', 'muğla': 'm', 'malatya': 'm', 'samsun': 's', 'trabzon': 't',
        'kayseri': 'k', 'konya': 'k'}
_FOLD = str.maketrans({'ç': 'c', 'ğ': 'g', 'ı': 'i', 'ö': 'o', 'ş': 's', 'ü': 'u', 'â': 'a', 'î': 'i', 'û': 'u'})
CITY.update({k.translate(_FOLD): v for k, v in list(CITY.items())})
LETTER = {'be': 'b', 'ce': 'c', 'de': 'd', 'fe': 'f', 'ge': 'g', 'he': 'h', 'je': 'j', 'ke': 'k', 'ka': 'k', 'le': 'l', 'me': 'm', 'ne': 'n', 'pe': 'p',
          're': 'r', 'se': 's', 'te': 't', 've': 'v', 'ye': 'y', 'ze': 'z', 'ku': 'q', 'kü': 'q', 'iks': 'x', 'dabılyu': 'w'}
TLD = {'com', 'net', 'org', 'edu', 'gov', 'tr', 'co', 'me', 'io', 'info', 'biz', 'av', 'bel', 'k12', 'mil', 'pol', 'gen', 'web', 'tv', 'app',
       'dev', 'ai', 'uk', 'de', 'eu', 'us'}
AT = {'at', 'et', '@'}
EMAIL_GLUE = 2          # plain words glued into a local part without connectors ('Sevda Ekiz at' -> sevdaekiz)
STOP = {'adresim', 'adres', 'adresi', 'adresimiz', 'mail', 'mailim', 'maili', 'mailimiz', 'eposta', 'e-posta', 'epostam', 'postam', 'benim',
        'şu', 'su', 'evet', 'tamam', 'olarak', 'şöyle', 'soyle', 'yazıyorum', 'yazın', 'yazar', 'misiniz', 'mısınız', 'hanım', 'bey', 've',
        'ile', 'de', 'da', 'bir', 've', 'hocam', 'efendim', 'iste', 'işte', 'yani', 'aynen', 'mailine', 'mailinize', 'adresine', 'adresinize',
        'gönderin', 'gönderir', 'atın', 'atar', 'şeyi', 'şey', 'size', 'bana', 'onu', 'bu', 'o', 'var', 'yok', 'olan', 'için', 'gibi', 'ama',
        'fakat', 'ben', 'sen', 'biz', 'siz', 'adım', 'ismim', 'adı', 'ismi', 'ki', 'mi', 'mı', 'mu', 'mü', 'ya', 'hayır', 'peki', 'yazayım',
        'söyleyeyim', 'kaydedin', 'not', 'alın', 'yazdınız', 'gönderdim', 'gönderiyorum', 'attım', 'şimdi', 'tekrar', 'yeni', 'eski', 'hani', 'değil', 'degil', 'evet'}
NUMW = {'sıfır', 'bir', 'iki', 'üç', 'dört', 'beş', 'altı', 'yedi', 'sekiz', 'dokuz', 'on', 'yirmi', 'otuz', 'kırk', 'elli', 'altmış', 'yetmiş',
        'seksen', 'doksan', 'yüz', 'bin'}
_EP = re.compile(r'^(.*?)([.,!?;:]*)$')
_DIGITS_SPACES_RE = re.compile(r'[\d ]+')
_FILLER_EMAIL_RE = re.compile(r'[eaıi]*[eaı]{2,}')
_TRAILING_PUNCT = frozenset('.,!?;:')


def _bare(tok):
    if not tok or tok[-1] not in _TRAILING_PUNCT:
        return tok
    return _EP.match(tok).group(1)


def _num(words):
    if len(words) == 1 and low(words[0]) in LONE: return str(LONE[low(words[0])])   # 0.6.10: a lone on / yüz / bin is a number inside an address
    out = itn_text(' '.join(words))
    return out.replace(' ', '') if _DIGITS_SPACES_RE.fullmatch(out) else None


def _piece(words):
    """Tokens of one segment (no connectors) -> written text, or None when they do not form an address piece."""
    lw = [low(_bare(w)) for w in words]
    out, i = [], 0
    while i < len(lw):
        w = lw[i]
        if w in NUMW:
            j = i
            while j < len(lw) and lw[j] in NUMW: j += 1
            n = _num(lw[i:j])
            if n is None: return None
            out.append(n); i = j; continue
        if w in CITY and ((i + 1 < len(lw) and lw[i + 1] in CITY) or (i > 0 and lw[i - 1] in CITY)):
            out.append(CITY[w]); i += 1; continue
        if w in ('çift', 'cift') and i + 1 < len(lw) and lw[i + 1] == 've':
            out.append('w'); i += 2; continue
        if len(w) == 1 or w.isdigit(): out.append(w); i += 1; continue
        if w in LETTER and len(lw) > 1: out.append(LETTER[w]); i += 1; continue
        j = i + 1
        while j < len(lw) and len(lw[j]) == 1: j += 1
        if j - i > 2 and ''.join(lw[i + 1:j]).translate(_FOLD) == w.translate(_FOLD): out.append(w); i = j; continue   # spelled confirmation
        out.append(w); i += 1
    return ''.join(out).translate(_FOLD)


def _domain(toks, k):
    """toks[k:] after the at sign -> (written domain, end index, trailing punctuation) or None."""
    segs, cur, j = [], [], k
    while j < len(toks):
        b = low(_bare(toks[j]))
        if b == 'nokta':
            if not cur: return None
            segs.append(cur); cur = []; j += 1; continue
        if cur and len(cur) >= 4: break
        cur.append(toks[j]); j += 1
        if _bare(toks[j - 1]) != toks[j - 1]: break           # punctuation ends the address
        nxt = low(_bare(toks[j])) if j < len(toks) else None
        if segs and nxt != 'nokta':
            ahead = [low(_bare(x)) for x in toks[j:j + 4 - len(cur) + 1]]
            if 'nokta' in ahead and all(_bare(x) == x for x in toks[j - 1:j + ahead.index('nokta')]): continue   # multi-token middle part
            # last part: one TLD token, or two single letters ('T R')
            if len(cur) == 1 and len(_bare(cur[0])) == 1 and nxt and len(nxt) == 1: cur.append(toks[j]); j += 1
            elif len(cur) == 1 and low(_bare(cur[0])) in LETTER and nxt in LETTER: cur.append(toks[j]); j += 1   # 'te re' = tr
            break
    if cur: segs.append(cur)
    if len(segs) < 2: return None
    FIX = {'ko': 'co', 'kom': 'com'}
    last = ''.join(LETTER.get(low(_bare(x)), low(_bare(x))) if len(segs[-1]) > 1 else low(_bare(x)) for x in segs[-1]).translate(_FOLD)
    if FIX.get(last, last) not in TLD: return None
    parts = [_piece(s) for s in segs]
    if any(p is None or p == '' for p in parts): return None
    parts = [FIX.get(x, x) for x in parts]
    return '.'.join(parts), j, _EP.match(toks[j - 1]).group(2)


def _local(toks, a):
    """Local part ending before index a -> (written local part, start index) or None."""
    i, plain, pieces = a, 0, []
    while i > 0:
        t = toks[i - 1]; b = low(_bare(t))
        if _bare(t) != t and not (_EP.match(t).group(2) == ',' and pieces and (b in CITY or b == 'nokta')
                                  and (pieces[-1][0] == 'sep' or low(_bare(pieces[-1][1])) in CITY)): break   # punctuation before the address
        if b in ('nokta', 'tire', 'çizgi', 'artı', 'arti'):
            sep = {'nokta': '.', 'tire': '-', 'çizgi': '-', 'artı': '+', 'arti': '+'}[b]
            if i >= 2 and low(toks[i - 2]) == 'alt': sep = '_'; i -= 1
            pieces.append(('sep', sep)); i -= 1; continue
        if b == 've' and i >= 2 and low(toks[i - 2]) in ('çift', 'cift'):          # 'çift ve' = w
            pieces.append(('w', t)); pieces.append(('w', toks[i - 2])); i -= 2; continue
        if (b in STOP and not (b in NUMW or len(b) == 1)) or _FILLER_EMAIL_RE.fullmatch(b): break    # stop words, fillers (eee, ııı)
        is_plain = not (b in NUMW or b in CITY or len(b) == 1 or b.isdigit() or b in LETTER)
        if is_plain:
            # with a connector in the address, a plain word must sit right before one ('Belli kamile nokta akkuş' -> kamile.akkus);
            # without connectors up to 3 glued words ('Ahmet Erdem P M K at' -> ahmeterdempmk)
            if any(k == 'sep' for k, _ in pieces):
                if pieces[-1][0] != 'sep': break
            elif plain >= EMAIL_GLUE: break
            else: plain += 1
        pieces.append(('w', t)); i -= 1
    if not pieces or pieces[-1][0] == 'sep': return None
    pieces.reverse()
    out, run = [], []
    for kind, v in pieces + [('sep', '')]:
        if kind == 'w': run.append(v); continue
        if run:
            p = _piece(run)
            if p is None: return None
            out.append(p); run = []
        out.append(v)
    return ''.join(out), i


def email_spans(toks):
    """Tokens -> [(start, end, written address)] for spoken e-mail addresses, left to right, non-overlapping."""
    out, k, floor, n = [], 0, 0, len(toks)
    while k < n:
        t = toks[k]
        # Only tokens with no trailing punctuation equal to 'at', 'et', '@', or 'kuyruklu' (case-insensitive) can trigger.
        if k > floor and len(t) in (1, 2, 8) and t[0] in 'aAeE@kK':
            b = low(t)
            kuyruk = b == 'kuyruklu' and k + 1 < n and low(_bare(toks[k + 1])) == 'a'   # 'kuyruklu a' = @
            if b in AT or kuyruk:
                a = k + 2 if kuyruk or (k + 1 < n and low(_bare(toks[k + 1])) in ('işareti', 'isareti')) else k + 1   # 'et işareti'
                d = _domain(toks, a)
                l = _local(toks[floor:], k - floor) if d else None
                if d and l:
                    (dom, end, punct), (loc, start) = d, l
                    out.append((start + floor, end, f'{loc}@{dom}{punct}'))
                    k = floor = end
                    continue
        k += 1
    return out


def email_itn(text):
    """Only the e-mail rewrite: spoken addresses in a model output -> written addresses; other text unchanged."""
    toks = text.split()
    for s, e, tok in reversed(email_spans(toks)): toks[s:e] = [tok]
    return ' '.join(toks)


# ---- car model and engine names (0.6.9) ---------------------------------------------------------------------------------------------------
_ENGINE = re.compile(r"^(e?TS|GT|TD|eTD)[İI]((?:['’][a-zçğıöşü]+)?[.,!?;:]*)$")
_ID_NUM = re.compile(r"^(\d)((?:['’][a-zçğıöşü]+)?[.,!?;:]*)$")
_ENGINE_W = re.compile(r"^(e?TS|GT|e?TD)I(['’]|[.,!?;:]|$)")
_ETSI_LAST = re.compile(r"^[İI][.,!?;:]*$")
_HALF = {'bir': '1.5', 'iki': '2.5', 'Bir': '1.5', 'İki': '2.5', '1': '1.5', '2': '2.5'}


def _car_models(out):
    """Volkswagen model and engine names as the maker writes them: 'ay di 4' -> 'ID.4' (and "ay di üçe" -> "ID.3'e"), 'TSİ' / 'GTİ' / 'TDİ'
    -> 'TSI' / 'GTI' / 'TDI', spelled 'E T S İ' -> 'eTSI', 'bir buçuk' / 'iki buçuk' before an engine name -> '1.5' / '2.5'."""
    n = len(out)
    res, k = [], 0
    has_bucuk = False
    has_empty = False
    while k < n:
        t, i, j = out[k]
        if len(t) == 2 and t[0] in 'aA' and t[1] in 'yY' and k + 2 < n:
            t1 = out[k + 1][0]
            if len(t1) == 2 and t1.lower() == 'di':
                t2 = out[k + 2][0]
                if t2 and t2[0].isdigit() and _ID_NUM.match(t2):
                    res.append(('ID.' + t2, i, out[k + 2][2])); k += 3; continue
        elif t == 'E' and k + 3 < n and out[k + 1][0] == 'T' and out[k + 2][0] == 'S' and _ETSI_LAST.match(out[k + 3][0]):
            res.append(('eTSI' + out[k + 3][0][1:], i, out[k + 3][2])); k += 4; continue
        elif len(t) >= 3 and t[0] in 'eGT':
            m = _ENGINE.match(t)
            if m: t = m.group(1).replace('ETD', 'eTD') + 'I' + m.group(2)
        if t == 'buçuk':
            has_bucuk = True
        elif t == '':
            has_empty = True
        res.append((t, i, j)); k += 1
    if has_bucuk:
        for k in range(len(res) - 2):                                     # 'bir buçuk' + engine -> '1.5'
            a, i, _ = res[k]
            b, _, j = res[k + 1]
            if b == 'buçuk' and a in _HALF and _ENGINE_W.match(res[k + 2][0]):
                res[k:k + 2] = [(_HALF[a], i, j), ('', j, j)]
                has_empty = True
    if has_empty:
        res = [x for x in res if x[0] != '']
    return _engine_sizes(_decimal_points(res))


# ---- decimals (0.6.12) ------------------------------------------------------------------------------------------------------------------------
_PAIR = re.compile(r"^([1-3]) (\d)((?:['’][a-zçğıöşü]+)?[.,!?;:]*)$")          # a run of two single digits: '1 5', "1 5'lik"
_DIGIT = re.compile(r"^(\d)((?:['’][a-zçğıöşü]+)?[.,!?;:]*)$")
_ENGINE_CTX = {'tsi', 'tdi', 'gti', 'etsi', 'etdi', 'tfsi', 'tce', 'dci', 'hdi', 'crdi', 'turbo', 'motor', 'motoru', 'motorlu', 'motorun',
               'motorda', 'motordan', 'motorla', 'motoruyla', 'benzinli', 'dizel', 'hibrit', 'hybrid', 'ehybrid', 'litre', 'litrelik'}
_MODEL_CTX = {'golf', 'polo', 'taigo', 't-roc', 'troc', 'tiguan', 'passat', 'jetta', 'arteon', 'touran', 'touareg', 'caddy', 'amarok',
              'transporter', 'leon', 'ibiza', 'arona', 'ateca', 'tarraco', 'formentor', 'octavia', 'superb', 'fabia', 'scala', 'kamiq', 'karoq',
              'kodiaq', 'egea', 'clio', 'megane', 'captur', 'corolla', 'civic', 'focus', 'astra', 'corsa', 'i20', 'i30', 'yaris', 'juke'}
_SIZE = {'1': set('0234568'), '2': set('05'), '3': set('0')}           # common engine sizes, for pairs with no context of their own
_FILLER = {'eee', 'ee', 'ııı', 'ıı', 'ı', 'hani', 'şey', 'yani'}


def _engine_sizes(res):
    """'Golf 1 5 TSI' -> 'Golf 1.5 TSI': a two-digit run is an engine size when an engine word follows it, a car model or 'model...' comes
    before it (fillers skipped) or a 'model...' word follows it (those two only for a common size: 1.0-1.6, 1.8, 2.0, 2.5, 3.0); once one
    is found, the other runs of a common size in the text follow."""
    pairs = [
        k for k, (t, _, _) in enumerate(res)
        if len(t) >= 3 and '1' <= t[0] <= '3' and t[1] == ' ' and _PAIR.match(t)
    ]
    if not pairs: return res
    cores = [low(_split(t)[1]) for t, _, _ in res]
    folded = [c.replace('ı', 'i') for c in cores]                    # 'TSI' lowers to 'tsı'

    size = lambda k: (lambda m: m.group(2) in _SIZE[m.group(1)])(_PAIR.match(res[k][0]))

    def direct(k):                                                    # an engine word: any pair; a model name / 'model...': common sizes only
        p = k - 1
        while p >= 0 and cores[p] in _FILLER: p -= 1
        prev, nxt = (folded[p] if p >= 0 else ''), (folded[k + 1] if k + 1 < len(folded) else '')
        return nxt in _ENGINE_CTX or (size(k) and (prev in _MODEL_CTX or prev.startswith('model') or nxt.startswith('model')))
    hit = {k for k in pairs if direct(k)}
    if hit: hit |= {k for k in pairs if size(k)}
    out = list(res)
    for k in hit:
        m = _PAIR.match(res[k][0]); out[k] = (f'{m.group(1)}.{m.group(2)}{m.group(3)}', res[k][1], res[k][2])
    return out


def _decimal_points(res):
    """'bir nokta beş' -> '1.5', 'sıfır virgül beş' -> '0,5' (a single digit, nokta / virgül, a single digit)."""
    out, k, n = [], 0, len(res)
    while k < n:
        if k + 2 < n:
            b = res[k + 1][0]
            if b and b[0] in 'nNvV':
                lb = low(b)
                if lb in ('nokta', 'virgül'):
                    c = res[k + 2][0]
                    mc = _DIGIT.match(c) if (c and c[0].isdigit()) else None
                    if mc:
                        a, i, _ = res[k]
                        pa, ca, qa = _split(a)
                        if not qa:
                            av = '1' if low(ca) == 'bir' else ca if (len(ca) == 1 and ca.isdigit()) else None
                            if av:
                                out.append((f"{pa}{av}{'.' if lb == 'nokta' else ','}{mc.group(1)}{mc.group(2)}", i, res[k + 2][2]))
                                k += 3
                                continue
        out.append(res[k]); k += 1
    return out


# ---- proper noun + suffix -> apostrophe (0.6.8) ---------------------------------------------------------------------------------------------
from .itn_names import PERSON as _PERSON_NAMES, OTHER as _OTHER_NAMES, NEVER as _NEVER_SPLIT


def _tr_lower(s):
    return s.replace('İ', 'i').replace('I', 'ı').lower()


_PROPER = {_tr_lower(n): n for n in _PERSON_NAMES}
_PROPER.update({_tr_lower(n): n for n in _OTHER_NAMES})                    # a place / brand spelling wins over a same-spelled person name
_PERSON = frozenset(_tr_lower(n) for n in _PERSON_NAMES) - {_tr_lower(n) for n in _OTHER_NAMES}
_NEVER = frozenset(_NEVER_SPLIT)
_PV = set('aeıioöuü')
_PP = re.compile(r"^(.*?)([.,!?;:]*)$")


_PROPER_SUF_TABLE = {}
for _back in (False, True):
    for _rnd in (False, True):
        for _voiceless in (False, True):
            for _endv in (False, True):
                _A = 'a' if _back else 'e'
                _I = ('u' if _rnd else 'ı') if _back else ('ü' if _rnd else 'i')
                _D = 't' if _voiceless else 'd'
                _y, _n = ('y', 'n') if _endv else ('', '')
                _PROPER_SUF_TABLE[(_back, _rnd, _voiceless, _endv)] = frozenset(
                    {_y + _A, _y + _I, _n + _I + 'n', _D + _A, _D + _A + 'n', _D + _A + 'ki', _y + 'l' + _A}
                )
_ALL_PROPER_SUFS = frozenset().union(*_PROPER_SUF_TABLE.values())
_PROPER_SUF_LENS_BY_LAST = {}
for _s in _ALL_PROPER_SUFS:
    _PROPER_SUF_LENS_BY_LAST.setdefault(_s[-1], set()).add(len(_s))
_PROPER_SUF_LENS_BY_LAST = {k: tuple(sorted(v)) for k, v in _PROPER_SUF_LENS_BY_LAST.items()}
_PERSON_BLOCKED_SUFS = frozenset(('a', 'e', 'ya', 'ye'))
_BACK_V = frozenset('aıou')
_RND_V = frozenset('ouöü')
_VOICELESS_P = frozenset('çfhkpsşt')


def _proper_suffixes(stem):
    """Case suffixes a name takes, by vowel harmony and buffer letters: a/e/ya/ye, ı/i/u/ü/yı.., da/ta.., dan/tan.., ın/nın.., -daki, la/yla."""
    v = 'e'
    for c in reversed(stem):
        if c in _PV:
            v = c
            break
    last = stem[-1]
    return _PROPER_SUF_TABLE[(v in _BACK_V, v in _RND_V, last in _VOICELESS_P, last in _PV)]


def _proper(tok, cased):
    """'nihatla' -> "Nihat'la" (cased text) / "nihat'la" (lowercase text); any other token unchanged."""
    if not tok:
        return tok
    if tok[-1] in _TRAILING_PUNCT:
        core, punct = _PP.match(tok).groups()
    else:
        core, punct = tok, ''
    if len(core) <= 3 or not core[0].isalpha() or "'" in core or '’' in core:
        return tok
    lc = core if core.islower() else low(core)
    lens = _PROPER_SUF_LENS_BY_LAST.get(lc[-1])
    if lens is None or lc in _PROPER or lc in _NEVER:
        return tok
    # Check candidate suffix lengths in ascending order (= descending stem length k).
    n = len(lc)
    for slen in lens:
        k = n - slen
        if k <= 2:
            break
        suf = lc[k:]
        if suf not in _ALL_PROPER_SUFS:
            continue
        stem = lc[:k]
        if stem in _PROPER and suf in _proper_suffixes(stem) and not (stem in _PERSON and suf in _PERSON_BLOCKED_SUFS):
            return (_PROPER[stem] if cased else core[:k]) + "'" + core[k:] + punct
    return tok


if __name__ == '__main__':
    import sys
    for line in sys.stdin:
        print(itn_text(line.rstrip('\n')))
