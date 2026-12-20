"""Conservative Inline XBRL transformation support.

Only explicitly recognized namespace/version and transformation names are
applied. Unsupported or invalid values remain available in their raw form.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

IxtNamespace = str

_REGISTRY_NAMESPACES = {
    "http://www.xbrl.org/inlineXBRL/transformation/2010-04-20",
    "http://www.xbrl.org/inlineXBRL/transformation/2011-07-31",
    "http://www.xbrl.org/inlineXBRL/transformation/2015-02-26",
    "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12",
    "http://www.xbrl.org/inlineXBRL/transformation/2022-02-16",
}
_SEC_NAMESPACES = {
    "https://www.sec.gov/inlineXBRL/transformation/2015-08-31",
    "http://www.sec.gov/inlineXBRL/transformation/2015-08-31",
}
SUPPORTED_TRANSFORMATION_NAMESPACES = frozenset(
    _REGISTRY_NAMESPACES | _SEC_NAMESPACES
)

_STATE_CODES = {
    "alabama": "AL",
    "alaska": "AK",
    "arizona": "AZ",
    "arkansas": "AR",
    "california": "CA",
    "colorado": "CO",
    "connecticut": "CT",
    "delaware": "DE",
    "district of columbia": "DC",
    "florida": "FL",
    "georgia": "GA",
    "hawaii": "HI",
    "idaho": "ID",
    "illinois": "IL",
    "indiana": "IN",
    "iowa": "IA",
    "kansas": "KS",
    "kentucky": "KY",
    "louisiana": "LA",
    "maine": "ME",
    "maryland": "MD",
    "massachusetts": "MA",
    "michigan": "MI",
    "minnesota": "MN",
    "mississippi": "MS",
    "missouri": "MO",
    "montana": "MT",
    "nebraska": "NE",
    "nevada": "NV",
    "new hampshire": "NH",
    "new jersey": "NJ",
    "new mexico": "NM",
    "new york": "NY",
    "north carolina": "NC",
    "north dakota": "ND",
    "ohio": "OH",
    "oklahoma": "OK",
    "oregon": "OR",
    "pennsylvania": "PA",
    "rhode island": "RI",
    "south carolina": "SC",
    "south dakota": "SD",
    "tennessee": "TN",
    "texas": "TX",
    "utah": "UT",
    "vermont": "VT",
    "virginia": "VA",
    "washington": "WA",
    "west virginia": "WV",
    "wisconsin": "WI",
    "wyoming": "WY",
    "ontario": "ON",
    "ontario, canada": "ON",
    "alberta": "AB",
    "alberta, canada": "AB",
    "british columbia": "BC",
    "british columbia, canada": "BC",
    "manitoba": "MB",
    "manitoba, canada": "MB",
    "quebec": "QC",
    "québec": "QC",
    "quebec, canada": "QC",
    "nova scotia": "NS",
    "new brunswick": "NB",
    "saskatchewan": "SK",
    "newfoundland": "NL",
    "newfoundland and labrador": "NL",
    "prince edward island": "PE",
    "yukon": "YT",
    "northwest territories": "NT",
    "nunavut": "NU",
}
_COUNTRY_CODES = {
    "united states": "US",
    "united states of america": "US",
    "canada": "CA",
    "united kingdom": "GB",
    "great britain": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "cayman islands": "KY",
    "bermuda": "BM",
    "australia": "AU",
    "new zealand": "NZ",
    "germany": "DE",
    "france": "FR",
    "ireland": "IE",
    "japan": "JP",
    "china": "CN",
    "hong kong": "HK",
    "singapore": "SG",
    "switzerland": "CH",
    "netherlands": "NL",
    "belgium": "BE",
    "luxembourg": "LU",
    "italy": "IT",
    "spain": "ES",
    "portugal": "PT",
    "sweden": "SE",
    "norway": "NO",
    "denmark": "DK",
    "finland": "FI",
    "india": "IN",
    "south korea": "KR",
    "korea, republic of": "KR",
    "taiwan": "TW",
    "mexico": "MX",
    "brazil": "BR",
    "argentina": "AR",
    "south africa": "ZA",
    "israel": "IL",
    "united arab emirates": "AE",
    "czech republic": "CZ",
    "poland": "PL",
    "austria": "AT",
    "iceland": "IS",
    "costa rica": "CR",
    "puerto rico": "PR",
    "guernsey": "GG",
    "jersey": "JE",
    "isle of man": "IM",
    "monaco": "MC",
    "liechtenstein": "LI",
}
_EDGAR_COUNTRY_CODES = {
    "united states": "X1",
    "canada": "Z4",
    "cayman islands": "E9",
    "united kingdom": "X0",
    "great britain": "X0",
}
_EXCHANGE_CODES = {
    "nasdaq": "NASDAQ",
    "nasdaq stock market": "NASDAQ",
    "nasdaq global select market": "NASDAQ",
    "nasdaq global market": "NASDAQ",
    "nasdaq capital market": "NASDAQ",
    "new york stock exchange": "NYSE",
    "nyse": "NYSE",
    "nyse arca": "NYSEArca",
    "nyse american": "NYSEAMER",
    "nyse american llc": "NYSEAMER",
    "nyse mkt": "NYSEAMER",
    "nyse national": "NYSENAT",
    "nasdaq bx": "BX",
    "nasdaq bx, inc.": "BX",
    "nasdaq ise": "ISE",
    "nasdaq gemx": "GEMX",
    "nasdaq mrx": "MRX",
    "nasdaq phlx": "Phlx",
    "nasdaq phlx llc": "Phlx",
    "box exchange llc": "BOX",
    "box exchange": "BOX",
    "cboe": "CBOE",
    "cboe exchange, inc.": "CBOE",
    "cboe c2": "C2",
    "cboe c2 exchange, inc.": "C2",
    "cboe byx": "CboeBYX",
    "cboe bzx": "CboeBZX",
    "edga": "CboeEDGA",
    "edgx": "CboeEDGX",
    "investors exchange": "IEX",
    "investors exchange llc": "IEX",
    "miami international securities exchange": "MIAX",
    "miax pearl": "PEARL",
    "miax pearl, llc": "PEARL",
    "chicago stock exchange": "CHX",
    "chicago stock exchange, inc.": "CHX",
    "national stock exchange": "NSX",
    "finra": "FINRA",
}
_FILER_CATEGORIES = {
    "large accelerated filer": "LAF",
    "accelerated filer": "AF",
    "non-accelerated filer": "NAF",
    "smaller reporting company": "SRC",
    "emerging growth company": "EGC",
}

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
_NUMBERS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
_SCALES = {
    "hundred": 100,
    "thousand": 1_000,
    "million": 1_000_000,
    "billion": 1_000_000_000,
}


@dataclass(frozen=True, slots=True)
class InlineXbrlTransformResult:
    """Normalized value plus explicit status; raw source stays on the fact."""

    transformed_value: str | None
    decimal_value: Decimal | None
    status: str
    warning: str | None = None


def normalize_transformation_name(value: str | None) -> str:
    """Return a normalized transformation local name without its prefix."""
    if not value:
        return ""
    return (
        value.rsplit(":", 1)[-1]
        .strip()
        .lower()
        .replace("-", "")
        .replace("_", "")
    )


def _decimal_text(value: Decimal) -> str:
    """Serialize a Decimal as a non-exponent xs:decimal lexical value."""
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"", "-0", "+0"} else text


def _decimal(value: str) -> Decimal | None:
    candidate = value.strip()
    if not candidate or len(candidate) > 1_000:
        return None
    try:
        result = Decimal(candidate)
    except InvalidOperation:
        return None
    if not result.is_finite() or abs(result.adjusted()) > 1_000:
        return None
    return result


def _positive_number(
    value: str,
    *,
    decimal_separator: str,
    allow_units: bool = False,
    allow_apostrophe: bool = False,
) -> Decimal | None:
    text = value.strip().replace("\u00a0", " ").replace("\u202f", " ")
    text = text.translate(
        str.maketrans({"−": "-", "＋": "+", "．": ".", "，": ","})
    )
    text = text.replace("’", "'")
    if allow_units:
        text = re.sub(r"^[^\d+\-.,]+", "", text)
        text = re.sub(r"[^\d]+$", "", text)
    if allow_apostrophe:
        text = text.replace("'", "")
    text = text.replace(" ", "")
    if decimal_separator == ".":
        grouping = ","
        decimal_char = "."
    else:
        grouping = "."
        decimal_char = ","
    if text.count(decimal_char) > 1:
        return None
    integer, sep, fraction = text.partition(decimal_char)
    if grouping in fraction:
        return None
    integer = integer.replace(grouping, "")
    if not re.fullmatch(r"[+-]?\d*", integer) or not re.fullmatch(
        r"\d*" if not sep else r"\d+", fraction
    ):
        return None
    if not integer and not fraction:
        return None
    normalized = (integer or "0") + (("." + fraction) if sep else "")
    return _decimal(normalized)


def _number_words(value: str) -> int | None:
    words = re.sub(r"[-,]", " ", value.lower()).split()
    if not words:
        return None
    total = 0
    current = 0
    seen = False
    for word in words:
        if word == "and":
            continue
        if word.isdigit():
            current += int(word)
            seen = True
        elif word in _NUMBERS:
            current += _NUMBERS[word]
            seen = True
        elif word == "hundred":
            current = max(current, 1) * 100
            seen = True
        elif word in _SCALES and word != "hundred":
            total += max(current, 1) * _SCALES[word]
            current = 0
            seen = True
        elif word in {"none", "no"} and len(words) == 1:
            return 0
        else:
            return None
    return total + current if seen else None


def _parse_english_date(value: str, *, day_first: bool) -> str | None:
    text = re.sub(r"[,./-]+", " ", value.strip())
    text = re.sub(r"\s+", " ", text)
    parts = text.split(" ")
    try:
        if len(parts) != 3:
            return None
        if parts[0].isalpha():
            month = _MONTHS.get(parts[0].lower())
            day = int(parts[1])
            year = int(parts[2])
        elif parts[1].isalpha():
            if day_first:
                day = int(parts[0])
                month = _MONTHS.get(parts[1].lower())
            else:
                month = _MONTHS.get(parts[0].lower())
                day = int(parts[1])
            year = int(parts[2])
        else:
            if day_first:
                day, month, year = (int(part) for part in parts)
            else:
                month, day, year = (int(part) for part in parts)
        if month is None:
            return None
        if year < 100:
            year += 2000
        if year < 1000:
            year += 2000
        return date(year, month, day).isoformat()
    except (ValueError, OverflowError):
        return None


def _quarter_end(value: str) -> str | None:
    text = re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
    ordinal = r"(?:[1-4](?:st|nd|rd|th)?|first|second|third|fourth)"
    match = re.fullmatch(
        rf"(?:q([1-4])\s+(\d{{4}})|(\d{{4}})\s+q([1-4])|"
        rf"({ordinal})\s+quarter\s+(\d{{4}})|"
        rf"(\d{{4}})\s+({ordinal})\s+quarter|"
        rf"last\s+quarter\s+(\d{{4}}))",
        text,
    )
    if not match:
        return None

    def quarter_number(token: str) -> int:
        names = {
            "first": 1,
            "second": 2,
            "third": 3,
            "fourth": 4,
        }
        normalized = token.lower()
        if normalized in names:
            return names[normalized]
        digits = re.sub(r"(?:st|nd|rd|th)$", "", normalized)
        return int(digits) if digits.isdigit() else 0

    if match.group(1):
        quarter_num, year = int(match.group(1)), int(match.group(2))
    elif match.group(3):
        year, quarter_num = int(match.group(3)), int(match.group(4))
    elif match.group(5):
        quarter_num, year = quarter_number(match.group(5)), int(match.group(6))
    elif match.group(7):
        year, quarter_num = int(match.group(7)), quarter_number(match.group(8))
    else:
        year, quarter_num = int(match.group(9)), 4
    month = quarter_num * 3
    day = 31 if month in {3, 12} else 30
    return date(year, month, day).isoformat()


def _parse_numeric_date(value: str, *, year_first: bool = False) -> str | None:
    parts = re.split(r"[/.-]", value.strip())
    if len(parts) != 3 or not all(item.isdigit() for item in parts):
        return None
    try:
        if year_first:
            year, month, day = (int(item) for item in parts)
        else:
            month, day, year = (int(item) for item in parts)
        if year < 100:
            year += 2000
        return date(year, month, day).isoformat()
    except (ValueError, OverflowError):
        return None


def _parse_month_year(value: str, *, year_first: bool = False) -> str | None:
    parts = re.split(r"[/.-]", value.strip())
    if len(parts) != 2 or not all(item.isdigit() for item in parts):
        return None
    try:
        year, month = (
            (int(parts[0]), int(parts[1]))
            if year_first
            else (int(parts[1]), int(parts[0]))
        )
        if year < 100:
            year += 2000
        if not 1 <= month <= 12:
            return None
        return f"{year:04d}-{month:02d}"
    except (ValueError, OverflowError):
        return None


def _parse_english_month_year(
    value: str, *, year_first: bool = False
) -> str | None:
    parts = re.sub(r"[,./-]+", " ", value.strip()).split()
    if len(parts) != 2:
        return None
    if year_first:
        year_text, month_text = parts
    else:
        month_text, year_text = parts
    month = _MONTHS.get(month_text.lower())
    if month is None or not year_text.isdigit():
        return None
    year = int(year_text)
    if year < 100:
        year += 2000
    return f"{year:04d}-{month:02d}"


def _parse_english_month_day(value: str, *, day_first: bool) -> str | None:
    parts = re.sub(r"[,./-]+", " ", value.strip()).split()
    if len(parts) != 2:
        return None
    if day_first:
        day_text, month_text = parts
    else:
        month_text, day_text = parts
    month = _MONTHS.get(month_text.lower())
    if month is None or not day_text.isdigit():
        return None
    try:
        date(2000, month, int(day_text))
    except ValueError:
        return None
    return f"--{month:02d}-{int(day_text):02d}"


def _duration_words(value: str) -> str | None:
    text = value.lower().replace(" and ", " ")
    pairs = re.findall(r"([a-z -]+?)\s+(years?|months?|weeks?|days?)\b", text)
    if not pairs:
        return None
    amounts: dict[str, int] = {}
    consumed = " ".join(f"{number} {unit}" for number, unit in pairs)
    for words, unit in pairs:
        number = _number_words(words.strip())
        if number is None:
            return None
        key = unit.rstrip("s")
        amounts[key] = amounts.get(key, 0) + number
    if not consumed or len(pairs) > 4:
        return None
    parts = "P"
    if amounts.get("year"):
        parts += f"{amounts['year']}Y"
    if amounts.get("month"):
        parts += f"{amounts['month']}M"
    if amounts.get("week"):
        parts += f"{amounts['week']}W"
    if amounts.get("day"):
        parts += f"{amounts['day']}D"
    return parts if parts != "P" else None


def _transform_value(name: str, raw: str) -> tuple[str | None, Decimal | None]:
    lexical = raw.strip().replace("\xa0", " ").replace("\u202f", " ")
    if name in {"numdotdecimal", "numdotdecimalapos"}:
        value = _positive_number(
            lexical,
            decimal_separator=".",
            allow_apostrophe=name.endswith("apos"),
        )
        return (
            (_decimal_text(value), value) if value is not None else (None, None)
        )
    if name in {"numcommadecimal", "numcommadecimalapos"}:
        value = _positive_number(
            lexical,
            decimal_separator=",",
            allow_apostrophe=name.endswith("apos"),
        )
        return (str(value), value) if value is not None else (None, None)
    if name in {"numunitdecimal", "numunitdecimalapos"}:
        value = _positive_number(
            lexical,
            decimal_separator=".",
            allow_units=True,
            allow_apostrophe=name.endswith("apos"),
        )
        return (str(value), value) if value is not None else (None, None)
    if name == "fixedzero":
        return "0", Decimal(0)
    if name == "fixedtrue":
        return "true", None
    if name == "fixedfalse":
        return "false", None
    if name == "fixedempty":
        return "", None
    if name in {"booleantrue", "booleanfalse"}:
        normalized = lexical.casefold()
        accepted = (
            {"true", "1", "yes"}
            if name == "booleantrue"
            else {"false", "0", "no"}
        )
        return (
            ("true" if name == "booleantrue" else "false", None)
            if normalized in accepted
            else (None, None)
        )
    if name in {"boolballotbox", "yesnoballotbox"}:
        if lexical in {"☒", "☑", "✓", "✔", "☐", "□"}:
            checked = lexical in {"☒", "☑", "✓", "✔"}
            if name == "boolballotbox":
                return ("true" if checked else "false"), None
            return ("Yes" if checked else "No"), None
        return None, None
    if name == "numwordsen":
        number = _number_words(lexical)
        return (
            (str(number), Decimal(number))
            if number is not None
            else (None, None)
        )
    if name == "datequarterend":
        result = _quarter_end(lexical)
        return (result, None) if result else (None, None)
    if name == "datedaymonthyear":
        result = _parse_english_date(lexical, day_first=True)
        return (result, None) if result else (None, None)
    if name == "datemonthdayyear":
        result = _parse_english_date(lexical, day_first=False)
        return (result, None) if result else (None, None)
    if name == "dateyearmonthday":
        result = _parse_numeric_date(lexical, year_first=True)
        return (result, None) if result else (None, None)
    if name == "datemonthyear":
        result = _parse_month_year(lexical)
        return (result, None) if result else (None, None)
    if name == "dateyearmonth":
        result = _parse_month_year(lexical, year_first=True)
        return (result, None) if result else (None, None)
    if name == "datedaymonthnameyearen":
        result = _parse_english_date(lexical, day_first=True)
        return (result, None) if result else (None, None)
    if name == "datemonthnamedayyearen":
        result = _parse_english_date(lexical, day_first=False)
        return (result, None) if result else (None, None)
    if name == "datemonthnameyearen":
        result = _parse_english_month_year(lexical)
        return (result, None) if result else (None, None)
    if name == "dateyearmonthnameen":
        result = _parse_english_month_year(lexical, year_first=True)
        return (result, None) if result else (None, None)
    if name == "datedaymonthnameen":
        result = _parse_english_month_day(lexical, day_first=True)
        return (result, None) if result else (None, None)
    if name == "datemonthnameday":
        result = _parse_english_month_day(lexical, day_first=False)
        return (result, None) if result else (None, None)
    if name in {"durday", "durhour", "durmonth", "durweek", "duryear"}:
        number = _decimal(lexical)
        if number is None:
            return None, None
        sign_prefix = "-" if number < 0 else ""
        number = abs(number)
        if name == "durhour":
            amount = format(number, "f").rstrip("0").rstrip(".")
            return f"{sign_prefix}PT{amount or '0'}H", None
        if name == "durday":
            days = int(number.to_integral_value(rounding="ROUND_HALF_UP"))
            return f"{sign_prefix}P{days}D", None
        if name == "durweek":
            days = int((number * 7).to_integral_value(rounding="ROUND_HALF_UP"))
            return f"{sign_prefix}P{days}D", None
        if name == "durmonth":
            months = int(number)
            days = int(
                ((number - months) * 30).to_integral_value(
                    rounding="ROUND_HALF_UP"
                )
            )
            if days == 30:
                months += 1
                days = 0
            suffix = f"{days}D" if days else ""
            return f"{sign_prefix}P{months}M{suffix}", None
        years = int(number)
        month_value = (number - years) * 12
        months = int(month_value)
        days = int(
            ((month_value - months) * 30).to_integral_value(
                rounding="ROUND_HALF_UP"
            )
        )
        if days == 30:
            months += 1
            days = 0
        if months == 12:
            years += 1
            months = 0
        parts = f"{years}Y" if years else ""
        parts += f"{months}M" if months else ""
        parts += f"{days}D" if days else ""
        return f"{sign_prefix}P{parts or '0D'}", None
    if name == "durwordsen":
        result = _duration_words(lexical)
        return (result, None) if result else (None, None)
    if name in {"exchnameen", "exchname"}:
        normalized = lexical.casefold().strip()
        if normalized.startswith("the "):
            normalized = normalized[4:]
        result = _EXCHANGE_CODES.get(normalized)
        if result is None:
            for suffix in (
                ", llc",
                " llc",
                ", inc.",
                " inc.",
                ", inc",
                " inc",
                ", ltd.",
                " ltd.",
                ", limited",
                " limited",
                ", corporation",
                " corporation",
            ):
                if normalized.endswith(suffix):
                    normalized = normalized[: -len(suffix)].strip()
                    break
            result = _EXCHANGE_CODES.get(normalized)
        return (result, None) if result else (None, None)
    if name == "stateprovnameen":
        result = _STATE_CODES.get(lexical.casefold().strip())
        return (result, None) if result else (None, None)
    if name == "countrynameen":
        result = _COUNTRY_CODES.get(lexical.casefold().strip())
        return (result, None) if result else (None, None)
    if name == "edgarprovcountryen":
        key = lexical.casefold().strip()
        result = _EDGAR_COUNTRY_CODES.get(key)
        if result is None:
            result = {
                "ontario": "A6",
                "alberta": "A0",
                "british columbia": "A1",
                "manitoba": "A2",
                "new brunswick": "A3",
                "newfoundland": "A4",
                "nova scotia": "A5",
                "prince edward island": "A7",
                "quebec": "A8",
                "québec": "A8",
                "saskatchewan": "A9",
                "yukon": "B0",
            }.get(key)
        if result is None:
            result = _STATE_CODES.get(key)
        return (result, None) if result else (None, None)
    if name == "entityfilercategoryen":
        result = _FILER_CATEGORIES.get(lexical.casefold().strip())
        return (result, None) if result else (None, None)
    return None, None


def transform_inline_xbrl_value(
    raw_value: str,
    format_name: str | None,
    format_namespace: str | None,
    *,
    scale: int | None = None,
    sign: str | None = None,
) -> InlineXbrlTransformResult:
    """Apply a known transform without guessing unknown namespace semantics."""
    if not format_name:
        return InlineXbrlTransformResult(
            None, _decimal(raw_value), "unformatted"
        )
    if not format_namespace:
        return InlineXbrlTransformResult(
            None,
            None,
            "unresolved_namespace",
            f"Cannot resolve namespace for transformation {format_name!r}.",
        )
    namespace = format_namespace.rstrip("/")
    if namespace not in SUPPORTED_TRANSFORMATION_NAMESPACES:
        return InlineXbrlTransformResult(
            None,
            None,
            "unsupported_namespace",
            f"Unsupported transformation namespace {format_namespace!r}.",
        )
    name = normalize_transformation_name(format_name)
    if namespace in _SEC_NAMESPACES and name not in {
        "boolballotbox",
        "yesnoballotbox",
        "durday",
        "durhour",
        "durmonth",
        "durweek",
        "duryear",
        "durwordsen",
        "numwordsen",
        "datequarterend",
        "exchnameen",
        "exchname",
        "stateprovnameen",
        "countrynameen",
        "edgarprovcountryen",
        "entityfilercategoryen",
    }:
        return InlineXbrlTransformResult(
            None,
            None,
            "unknown_format",
            f"Unknown SEC transformation {format_name!r}.",
        )
    if namespace not in _SEC_NAMESPACES and name not in {
        "numdotdecimal",
        "numcommadecimal",
        "numunitdecimal",
        "numdotdecimalapos",
        "numcommadecimalapos",
        "numunitdecimalapos",
        "fixedzero",
        "fixedtrue",
        "fixedfalse",
        "booleantrue",
        "booleanfalse",
        "fixedempty",
        "datedaymonthyear",
        "datemonthdayyear",
        "dateyearmonthday",
        "datemonthyear",
        "dateyearmonth",
        "datedaymonthnameyearen",
        "datemonthnamedayyearen",
        "datemonthnameyearen",
        "dateyearmonthnameen",
        "datedaymonthnameen",
        "datemonthnameday",
        "datequarterend",
        "numwordsen",
        "durday",
        "durhour",
        "durmonth",
        "durweek",
        "duryear",
        "durwordsen",
    }:
        return InlineXbrlTransformResult(
            None,
            None,
            "unknown_format",
            f"Transformation {format_name!r} is not implemented.",
        )
    value, numeric = _transform_value(name, raw_value)
    if value is None:
        return InlineXbrlTransformResult(
            None,
            None,
            "invalid_input",
            f"Value {raw_value!r} is not valid for transformation {format_name!r}.",
        )
    if numeric is not None:
        if sign == "-":
            numeric = -abs(numeric)
        elif sign == "+":
            numeric = abs(numeric)
        if scale is not None:
            try:
                numeric *= Decimal(10) ** scale
            except (InvalidOperation, OverflowError):
                return InlineXbrlTransformResult(
                    value,
                    None,
                    "invalid_scale",
                    f"Scale {scale} could not be applied safely.",
                )
        value = _decimal_text(numeric)
    elif sign or scale not in {None, 0}:
        return InlineXbrlTransformResult(
            value,
            None,
            "invalid_numeric_modifier",
            "sign/scale modifiers cannot be applied to a non-numeric transform.",
        )
    return InlineXbrlTransformResult(value, numeric, "transformed")


__all__ = [
    "InlineXbrlTransformResult",
    "SUPPORTED_TRANSFORMATION_NAMESPACES",
    "normalize_transformation_name",
    "transform_inline_xbrl_value",
]
