"""Helpers to read summer 2026 transfer fees from saved Wikipedia pages.

Used by src/build_summer_fees.py. Nothing here downloads anything: every function
works on HTML files already saved in data/raw/, so results are reproducible.
"""

import re
import unicodedata
from io import StringIO

import lxml.html
import pandas as pd

GBP_TO_EUR = 1.17   # average GBP/EUR rate during the summer 2026 window (BoE ~1.167-1.170, early Aug 2026)

# ---------------------------------------------------------------------------
# Text cleaning
# ---------------------------------------------------------------------------

FOOTNOTE = re.compile(r"\[[^\]]*\]")   # Wikipedia reference markers like [12], [nb 1], [a]


def strip_footnotes(text):
    """'£34.5m[12]' -> '£34.5m'. Missing values come back as ''."""
    if pd.isna(text):
        return ""
    return FOOTNOTE.sub("", str(text)).strip()


SPECIAL_LETTERS = str.maketrans({"ð": "d", "Ð": "D", "þ": "th", "Þ": "Th", "ø": "o", "Ø": "O", "æ": "ae",
                                 "Æ": "Ae", "ß": "ss", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ı": "i"})


def normalise_name(name):
    """Make names comparable across sources: 'Álex Jiménez' -> 'alex jimenez', 'Guðmundsson' -> 'gudmundsson'."""
    text = strip_footnotes(name).translate(SPECIAL_LETTERS)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))   # drop accents
    text = re.sub(r"\(.*?\)", " ", text)                               # drop '(on loan)' etc.
    text = re.sub(r"[^a-zA-Z\s'-]", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


# ---------------------------------------------------------------------------
# Club names
# ---------------------------------------------------------------------------

# words that don't identify a club: 'Stoke City' must not match 'Manchester City'
GENERIC_CLUB_WORDS = {"fc", "cf", "ac", "as", "sc", "afc", "club", "de", "calcio", "football", "futbol", "sv",
                      "vfl", "vfb", "tsg", "rc", "ssc", "ss", "ud", "ca", "cd", "rcd", "sd", "ogc", "fsv", "bsc",
                      "city", "united", "town", "real", "sporting", "athletic", "olympique", "stade", "spa", "s"}


def club_name_tokens(name):
    """Distinctive words of a club name: 'TSG 1899 Hoffenheim' -> {'hoffenheim'}."""
    words = normalise_name(name).replace("-", " ").split()
    return {w for w in words if w not in GENERIC_CLUB_WORDS and not w.isdigit() and len(w) > 1}


def match_club_name(name, candidates, threshold=0.6):
    """Best matching club name from `candidates`, or None. Requires a shared distinctive word."""
    import difflib
    best, best_score = None, 0.0
    a = club_name_tokens(name)
    for cand in candidates:
        b = club_name_tokens(cand)
        if not (a & b):
            continue
        score = len(a & b) / len(a | b) + 0.5 * difflib.SequenceMatcher(
            None, normalise_name(name), normalise_name(cand)).ratio()
        if score > best_score:
            best, best_score = cand, score
    return best if best_score >= threshold else None


# ---------------------------------------------------------------------------
# Fees
# ---------------------------------------------------------------------------

AMOUNT = re.compile(r"([€£])\s*(\d+(?:[.,]\d+)*)\s*(million|mln|m|k)?", re.IGNORECASE)
LOAN_RETURN_WORDS = ("loan return", "loan returm", "end of loan", "loan extended", "returning", "loan ended")
UNDISCLOSED_WORDS = ("", "—", "-", "–", "—n/a", "n/a", "undisclosed", "transfer", "nan", "?")


def amount_in_eur_m(currency, number, unit):
    """One money amount -> euro millions. Handles '1,000,000', '16,4m' (decimal comma), '£34.5m'."""
    if unit and re.fullmatch(r"\d+,\d{1,2}", number):
        number = number.replace(",", ".")          # European decimal comma: 16,4m = 16.4m
    else:
        number = number.replace(",", "")           # thousands separator: 1,000,000
    value = float(number)
    multiplier = {"m": 1e6, "mln": 1e6, "million": 1e6, "k": 1e3}.get((unit or "").lower(), 1)
    rate = GBP_TO_EUR if currency == "£" else 1.0
    return value * multiplier * rate / 1e6


def parse_fee(fee_text, heading="", move_type=""):
    """Classify one fee cell and extract the money.

    Returns (kind, base_eur_m, total_eur_m)
      kind: 'permanent', 'free', 'loan', 'loan_return' or 'undisclosed'
      base: guaranteed fee; total: base + add-ons/variables (same as base if none listed)
    """
    text = strip_footnotes(fee_text).lower()
    context = f"{text} {str(heading).lower()} {str(move_type).lower()}"

    if any(word in context for word in LOAN_RETURN_WORDS):
        return "loan_return", None, None
    if text.startswith("free") or "end of contract" in text or "free" in str(move_type).lower():
        return "free", 0.0, 0.0

    is_loan = ("loan" in context) and not any(
        w in context for w in ("definitive", "permanent", "redeem", "from loan to"))
    amounts = [amount_in_eur_m(*m) for m in AMOUNT.findall(fee_text if isinstance(fee_text, str) else "")]

    if amounts:
        base = amounts[0]
        if "+" in text:
            total = sum(amounts)               # '€70m + €10m variables'
        else:
            total = max(amounts)               # '€10m-€15m (incl. bonuses)'
        return ("loan" if is_loan else "permanent"), round(base, 2), round(total, 2)

    if is_loan:
        return "loan", None, None
    return "undisclosed", None, None


# ---------------------------------------------------------------------------
# Country list pages (England, Italy): one big table
# ---------------------------------------------------------------------------

def read_country_list(path):
    """Read a 'List of <country> football transfers summer 2026' page into a tidy table."""
    with open(path, encoding="utf-8") as f:
        html = f.read()
    table = pd.read_html(StringIO(html), match="Fee", flavor="lxml")[0]
    player_col = "Player" if "Player" in table.columns else "Name"
    tidy = pd.DataFrame({
        "player": table[player_col].map(strip_footnotes),
        "seller": table["Moving from"].map(strip_footnotes),
        "buyer": table["Moving to"].map(strip_footnotes),
        "fee_raw": table["Fee"].map(strip_footnotes),
        "date": pd.to_datetime(table["Date"].map(strip_footnotes), format="%d %B %Y", errors="coerce"),
    })
    parsed = tidy["fee_raw"].map(parse_fee)
    tidy["kind"] = parsed.str[0]
    tidy["fee_base_eur_m"] = parsed.str[1]
    tidy["fee_total_eur_m"] = parsed.str[2]
    return tidy


# ---------------------------------------------------------------------------
# Club season pages (La Liga, Serie A, Bundesliga, Ligue 1): one table per section
# ---------------------------------------------------------------------------

IN_HEADINGS = {"in", "transfers in", "loans in", "other acquisitions", "transfers"}
SQUAD_COLUMNS = {"Since", "Contract ends", "Date of birth (age)", "Signed in", "App"}


def flatten_columns(columns):
    """Two-row headers like ('Fee', 'Summer') -> 'Fee'."""
    flat = []
    for col in columns:
        if isinstance(col, tuple):
            parts = [str(p) for p in col if not str(p).startswith("Unnamed")]
            flat.append(parts[0] if parts else "")
        else:
            flat.append(str(col))
    return flat


def find_column(columns, pattern):
    for col in columns:
        if re.search(pattern, col, re.IGNORECASE):
            return col
    return None


def read_club_page(path, buyer):
    """Return the incoming transfers listed on one club season page (empty table if none)."""
    with open(path, encoding="utf-8") as f:
        doc = lxml.html.fromstring(f.read())

    rows = []
    for table_el in doc.xpath("//table"):
        if table_el.xpath("ancestor::table"):
            continue                                            # skip tables nested in tables
        header_text = " ".join(th.text_content() for th in table_el.xpath(".//th")).lower()
        if "fee" not in header_text:
            continue

        # the nearest headings above the table say what it is: 'In', 'Loans in', 'Out', ...
        headings = [h.text_content().strip() for h in
                    table_el.xpath("preceding::*[self::h2 or self::h3 or self::h4][position()<=3]")]
        heading = headings[-1].lower() if headings else ""
        window = next((h for h in reversed(headings) if "window" in h.lower()), "")
        if heading not in IN_HEADINGS or "winter" in window.lower():
            continue

        try:
            table = pd.read_html(StringIO(lxml.html.tostring(table_el, encoding="unicode")), flavor="lxml")[0]
        except ValueError:
            continue
        table.columns = flatten_columns(table.columns)
        if SQUAD_COLUMNS & set(table.columns):
            continue                                            # squad list, not a transfer table

        from_col = find_column(table.columns, r"\bfrom\b") or find_column(table.columns, r"^club$")
        if from_col is None:
            continue
        player_col = find_column(table.columns, r"^(player|name)$")
        fee_col = find_column(table.columns, r"fee")
        date_col = find_column(table.columns, r"^date$")
        type_col = find_column(table.columns, r"^type$")
        notes_col = find_column(table.columns, r"^notes?$")

        for _, r in table.iterrows():
            rows.append({
                "player": strip_footnotes(r.get(player_col)),
                "seller": strip_footnotes(r.get(from_col)),
                "buyer": buyer,
                "fee_raw": strip_footnotes(r.get(fee_col)),
                "date_raw": strip_footnotes(r.get(date_col)) if date_col else "",
                "move_type": " ".join(strip_footnotes(r.get(c)) for c in (type_col, notes_col) if c),
                "heading": heading,
            })

    tidy = pd.DataFrame(rows, columns=["player", "seller", "buyer", "fee_raw", "date_raw", "move_type", "heading"])
    # drop footer and section rows such as 'Spending: €20,100,000' or 'Winter'
    junk = tidy["player"].str.lower().str.contains(r"spending|^winter$|^summer$|no incoming|total", regex=True, na=True)
    junk |= tidy["date_raw"].str.lower().str.contains(r"spending|^winter$", regex=True, na=False)
    tidy = tidy[~junk & (tidy["player"] != "")].copy()

    tidy["date"] = pd.to_datetime(tidy["date_raw"], format="mixed", dayfirst=True, errors="coerce")
    parsed = [parse_fee(f, h, t) for f, h, t in zip(tidy["fee_raw"], tidy["heading"], tidy["move_type"])]
    tidy["kind"] = [p[0] for p in parsed]
    tidy["fee_base_eur_m"] = [p[1] for p in parsed]
    tidy["fee_total_eur_m"] = [p[2] for p in parsed]
    return tidy
