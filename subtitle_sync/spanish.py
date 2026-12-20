"""Map a displayed Spanish word to the tokens an acoustic model should hear."""

import re
import unicodedata

SMALL = (
    "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce "
    "quince dieciséis diecisiete dieciocho diecinueve veinte veintiuno veintidós veintitrés "
    "veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve"
).split()
TENS = "treinta cuarenta cincuenta sesenta setenta ochenta noventa".split()
HUNDREDS = (
    "ciento doscientos trescientos cuatrocientos quinientos seiscientos "
    "setecientos ochocientos novecientos".split()
)
NUMBER = re.compile(r"[0-9]+(?:[.,][0-9]+)?")
LEXEME = re.compile(r"[a-záéíóúüñ]+|[0-9]+(?:[.,][0-9]+)?|%")


def cardinal(n: int) -> str:
    """Spanish cardinal for 0 through 999,999, in a stand-alone reading."""
    if not 0 <= n < 1_000_000:
        raise ValueError("Expected an integer below one million")
    if n < 30:
        return SMALL[n]
    if n < 100:
        tens, unit = divmod(n, 10)
        return TENS[tens - 3] + (" y " + SMALL[unit] if unit else "")
    if n == 100:
        return "cien"
    if n < 1000:
        hundreds, tail = divmod(n, 100)
        prefix = HUNDREDS[hundreds - 1]
    else:
        thousands, tail = divmod(n, 1000)
        prefix = (
            "mil"
            if thousands == 1
            else re.sub(r"veintiuno$", "veintiún", re.sub(r"\buno$", "un", cardinal(thousands)))
            + " mil"
        )
    return prefix + (" " + cardinal(tail) if tail else "")


def spoken_tokens(text: str) -> tuple[str, ...]:
    """Preserve the display text elsewhere. A written 50% has three spoken tokens."""
    normalized = unicodedata.normalize("NFC", text.strip().lower())
    parts = []
    if re.match(r"[−-][0-9]", normalized):
        parts.append("menos")
    for item in LEXEME.findall(normalized):
        if item == "%":
            parts.extend(("por", "ciento"))
        elif NUMBER.fullmatch(item):
            whole, _, fraction = item.replace(".", ",").partition(",")
            if len(whole) > 6 or (len(whole) > 1 and whole.startswith("0")):
                parts.extend(SMALL[int(d)] for d in whole)
            else:
                parts.extend(cardinal(int(whole)).split())
            if fraction:
                parts.append("coma")
                parts.extend(SMALL[int(d)] for d in fraction)
        else:
            parts.append(item)
    return tuple(parts)
