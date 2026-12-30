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
    out = re.sub(r"\b(saat|saati) " + CLOCK + SUF + r"(?! \d)", r"\1 \2.\3\4", out, flags=re.I)
    out = re.sub(r"(?<![\d.,'] )(?<![\w.,'])" + CLOCK + AROUND, _around, out)
    return re.sub(r"(?<![\w.'])(?<!\b\w )([abcçdfghjklmnpqrsştvwxyz]) (\d{1,2})" + SUF + r"(?! \d| [a-zçğıöşü]\b)",
                  lambda m: m[0] if m[1] == "a" and int(m[2]) > 9 else f"{m[1].upper()}{m[2]}{m[3]}", out)
