#!/usr/bin/env python3
"""Sub Spotter: find the payments that keep repeating in your bank statement.

Reads CSV files exported from a bank, entirely on this computer.
"""

import argparse
import csv
import io
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path


class StatementError(Exception):
    """A problem the user can fix, shown without a traceback."""


@dataclass(frozen=True)
class Payment:
    date: date
    description: str
    amount: Decimal  # always positive


@dataclass(frozen=True)
class Cadence:
    label: str
    low: int  # shortest normal gap in days
    high: int  # longest normal gap in days
    days: int
    per_year: int
    minimum: int  # payments needed before we call it a pattern


CADENCES = [
    Cadence("weekly", 6, 8, 7, 52, 4),
    Cadence("fortnightly", 13, 15, 14, 26, 4),
    Cadence("every 4 weeks", 27, 29, 28, 13, 5),
    Cadence("monthly", 26, 35, 30, 12, 3),
    Cadence("quarterly", 85, 97, 91, 4, 3),
    Cadence("half-yearly", 175, 190, 182, 2, 3),
    Cadence("yearly", 355, 375, 365, 1, 2),
]


@dataclass
class Repeat:
    name: str
    cadence: Cadence
    payments: list
    varies: bool
    active: bool
    change: tuple | None  # (old amount, new amount, date of change)

    @property
    def last(self):
        return self.payments[-1]

    @property
    def typical(self):
        """Latest price for fixed payments, average for bills that vary."""
        if not self.varies:
            return self.last.amount
        total = sum(p.amount for p in self.payments)
        return (total / len(self.payments)).quantize(Decimal("0.01"))

    @property
    def yearly(self):
        return self.typical * self.cadence.per_year

    @property
    def unsure(self):
        return len(self.payments) < 3


# ---------------------------------------------------------------- reading


def parse_amount(text):
    """Return a signed Decimal, or None if the text isn't an amount."""
    text = re.sub(r"(?i)\b(rs\.?|inr)\s*", "", text.strip()).replace("\u2212", "-")
    found = re.search(r"\.?\d[\d.,'\u00a0\u202f ]*", text)
    if not found:
        return None
    digits = re.sub(r"['\s\u00a0\u202f]", "", found.group()).rstrip(".,")
    marks = [c for c in digits if c in ".,"]
    if marks:
        last = marks[-1]
        after = len(digits) - digits.rfind(last) - 1
        mixed = len(set(marks)) == 2
        # "1,234" is a thousand, "12,34" is twelve and a bit.
        is_decimal = marks.count(last) == 1 and (mixed or after != 3)
        if is_decimal:
            whole, _, part = digits.rpartition(last)
            digits = re.sub(r"[.,]", "", whole) + "." + part
        else:
            digits = re.sub(r"[.,]", "", digits)
    value = Decimal(digits)
    negative = "-" in text or text.startswith("(") or re.search(r"(?i)\bdr\b|\ddr\b", text)
    return -value if negative else value


DAY_FIRST = ["%d/%m/%Y", "%d/%m/%y"]
MONTH_FIRST = ["%m/%d/%Y", "%m/%d/%y"]
CLEAR_DATES = ["%Y/%m/%d", "%Y%m%d", "%d/%b/%Y", "%d/%b/%y", "%d/%B/%Y", "%b/%d/%Y", "%B/%d/%Y"]


def read_date(text, fmt):
    text = re.sub(r"[T ]+\d{1,2}:\d{2}.*$", "", text.strip())
    text = re.sub(r"[\s.,\-/]+", "/", text).strip("/")
    try:
        return datetime.strptime(text, fmt).date()
    except ValueError:
        return None


def choose_date_format(values, order=None):
    """Pick the one format that fits the column. Returns (format, is_a_guess)."""
    values = [v for v in values if re.search(r"\d", v)]
    if not values:
        raise StatementError("The date column has no dates in it.")

    def fits(fmt):
        return sum(read_date(v, fmt) is not None for v in values)

    allowed = CLEAR_DATES + (MONTH_FIRST if order == "month" else DAY_FIRST if order == "day"
                             else DAY_FIRST + MONTH_FIRST)
    scores = {fmt: fits(fmt) for fmt in allowed}
    best = max(scores.values())
    if best < len(values) * 0.6:
        raise StatementError(f"Couldn't read the dates. The first one is '{values[0][:30]}'.")
    winners = [fmt for fmt in allowed if scores[fmt] == best]
    if len(winners) == 1:
        return winners[0], False

    # 03/04/2027 can be read two ways. Statements are in date order, so use that.
    def in_order(fmt):
        days = [d for v in values if (d := read_date(v, fmt))]
        return days == sorted(days) or days == sorted(days, reverse=True)

    ordered = [fmt for fmt in winners if in_order(fmt)]
    if len(ordered) == 1:
        return ordered[0], False
    return winners[0], True


HEADINGS = {
    "type": r"^(dr ?/ ?cr|cr ?/ ?dr|debit ?/ ?credit|credit ?/ ?debit|type|transaction type|txn type)$",
    "date": r"\bdate\b",
    "description": r"descri|narration|particulars|details|merchant|payee|^name$|^memo$|^reference$",
    "debit": r"\bdebits?\b|withdraw|paid out|money out",
    "credit": r"\bcredits?\b|deposit|paid in|money in",
    "amount": r"\bamount\b|^value$",
}
ROLES = ("date", "description", "amount", "debit", "credit", "type")


def match_headings(row):
    """Map each role to the best column in a possible heading row."""
    cells = [re.sub(r"[_\s]+", " ", c).strip().lower() for c in row]
    found, used = {}, set()
    for role in ("type", "debit", "credit", "date", "amount", "description"):
        hits = [i for i, c in enumerate(cells)
                if i not in used and "balance" not in c and len(c) < 40
                and re.search(HEADINGS[role], c)]
        if hits:
            found[role] = hits[0]
            used.add(hits[0])
    return found


def decode(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def read_rows(path):
    path = Path(path)
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raise StatementError(f"There's no file called '{path}'.") from None
    except (IsADirectoryError, PermissionError):
        raise StatementError(f"Couldn't open '{path}'. Is it a file, and is it closed in Excel?") from None
    if raw[:4] == b"PK\x03\x04" or raw[:4] == b"%PDF" or raw[:4] == b"\xd0\xcf\x11\xe0":
        raise StatementError(f"'{path.name}' isn't a CSV file. Export your statement as CSV and try again.")
    text = decode(raw)
    if not text.strip():
        raise StatementError(f"'{path.name}' is empty.")
    best = []
    for mark in ",;\t|":
        try:
            rows = [r for r in csv.reader(io.StringIO(text), delimiter=mark) if any(c.strip() for c in r)]
        except csv.Error:
            continue
        if sum(len(r) > 2 for r in rows) > sum(len(r) > 2 for r in best) or not best:
            best = rows
    return best


def pick_column(wanted, header, role):
    """Turn a --xxx-col value (a heading or a number from 1) into an index."""
    for i, cell in enumerate(header):
        if cell.strip().lower() == wanted.strip().lower():
            return i
    if wanted.isdigit() and 1 <= int(wanted) <= len(header):
        return int(wanted) - 1
    raise StatementError(f"There's no column '{wanted}' to use for the {role}. "
                         f"The columns are: {', '.join(c.strip() or '(blank)' for c in header)}")


def load_statement(path, columns=None, order=None, spending=None):
    """Read one CSV. Returns (payments out, latest date seen, notes)."""
    columns = {k: v for k, v in (columns or {}).items() if v}
    rows = read_rows(path)
    name = Path(path).name

    def usable(cols):
        return "date" in cols and ("amount" in cols or "debit" in cols)

    start, cols = None, {}
    for i, row in enumerate(rows[:40]):
        guess = match_headings(row)
        if usable(guess):
            start, cols = i, guess
            break
    if start is not None:
        header, body = rows[start], rows[start + 1:]
    else:
        width = max(len(r) for r in rows)
        header = next(r for r in rows if len(r) == width)
        # Headings with unusual names still need skipping; bare data doesn't.
        named = any(v.strip().lower() in [c.strip().lower() for c in header] for v in columns.values())
        body = rows[rows.index(header) + 1:] if named else rows
    for role, wanted in columns.items():
        cols[role] = pick_column(wanted, header, role)
    if "amount" in columns:
        cols.pop("debit", None)
        cols.pop("credit", None)
    elif "debit" in columns:
        cols.pop("amount", None)
    if not usable(cols) or "description" not in cols:
        missing = [r for r in ("date", "description") if r not in cols]
        if "amount" not in cols and "debit" not in cols:
            missing.append("amount")
        raise StatementError(
            f"Couldn't tell which column in '{name}' is the {' or the '.join(missing)}. "
            "Point to it with --date-col, --description-col, --amount-col or --debit-col, "
            "using a heading or a number (1 is the first column).")

    def cell(row, role):
        i = cols.get(role)
        return row[i].strip() if i is not None and i < len(row) else ""

    notes = []
    fmt, guessed = choose_date_format([cell(r, "date") for r in body], order)
    if guessed:
        other = "--month-first" if fmt in DAY_FIRST else "--day-first"
        notes.append(f"Dates in {name} can be read two ways. If they look wrong, add {other}.")

    entries, skipped, labelled = [], 0, False
    for row in body:
        when = read_date(cell(row, "date"), fmt)
        if "debit" in cols:
            out, into = parse_amount(cell(row, "debit")), parse_amount(cell(row, "credit"))
            amount = -abs(out) if out else into
        else:
            amount = parse_amount(cell(row, "amount"))
            kind = cell(row, "type").lower()
            mark = re.match(r"(dr|debit|cr|credit)\b", kind) or re.search(
                r"(?<![a-z])(dr|cr)\b", cell(row, "amount").lower())
            if amount is not None and mark:
                labelled = True
                amount = -abs(amount) if mark.group(1).startswith("d") else abs(amount)
        if when is None or amount is None:
            skipped += 1
            continue
        # Drop control characters so a file can't send commands to the terminal.
        text = "".join(c if c.isprintable() else " " for c in cell(row, "description"))
        entries.append((when, " ".join(text.split()), amount))
    if not entries:
        raise StatementError(f"No payments could be read from '{name}'.")
    if skipped:
        notes.append(f"Skipped {skipped} row{'s' * (skipped > 1)} in {name} without a readable date and amount.")

    sign = {"negative": -1, "positive": 1}.get(spending)
    if sign is None:
        below = sum(a < 0 for *_, a in entries)
        above = sum(a > 0 for *_, a in entries)
        sign = -1 if "debit" in cols or labelled or below >= above else 1
        if sign == 1 and below:
            notes.append(f"Most amounts in {name} are positive, so those were read as spending. "
                         "If that's wrong, add --spending negative.")
    payments = [Payment(d, t or "(no description)", abs(a)) for d, t, a in entries if a * sign > 0]
    return payments, max(d for d, *_ in entries), notes


def combine(statements):
    """Join files, counting payments that appear in overlapping exports once."""
    most = Counter()
    for payments in statements:
        most |= Counter(payments)
    return sorted(most.elements(), key=lambda p: (p.date, p.description, p.amount))


# ---------------------------------------------------------------- finding

NOISE = set("""
    card payment payments purchase to from pos debit direct dd visa mastercard contactless
    online recurring subscription bill ref reference upi ach nach ecs si autopay transaction
    txn www http https com co uk in net org ltd limited inc llc pvt plc on at the
    jan feb mar apr may jun jul aug sep oct nov dec
""".upper().split())


def merchant_words(description):
    """The words that stay the same from one payment to the next."""
    words = []
    for word in re.findall(r"[^\W_]+", description.upper()):
        has_digit = any(c.isdigit() for c in word)
        short_name = len(word) <= 3 and not word.isdigit() and word[0].isalpha()  # such as O2
        if word in NOISE or (has_digit and not short_name):
            continue
        words.append(word)
    return words[:3] or description.upper().split()[:3]


def find_cadence(payments):
    """Return the rhythm these payments follow, or None."""
    gaps = [(b.date - a.date).days for a, b in zip(payments, payments[1:])]
    for c in CADENCES:
        if len(payments) < c.minimum:
            continue
        good = sum(c.low <= g <= c.high for g in gaps)
        # A payment may be missed now and then, but the next must land on the beat.
        on_beat = all(any(c.low * k <= g <= c.high * k for k in (1, 2, 3)) for g in gaps)
        if on_beat and good >= len(gaps) * 0.75:
            return c
    return None


def describe_amounts(payments):
    """Return (varies, latest price change)."""
    amounts = [p.amount for p in payments]
    changes = [(a.amount, b.amount, b.date) for a, b in zip(payments, payments[1:]) if a.amount != b.amount]
    if not changes:
        return False, None
    middle = sorted(amounts)[len(amounts) // 2]
    if len(changes) <= max(1, len(payments) // 5):
        return False, changes[-1]
    if all(abs(a - middle) <= middle * Decimal("0.05") for a in amounts):
        return False, None  # small wobble, such as a foreign exchange rate
    return True, None


def check(payments, name, until):
    """Turn a run of payments into a Repeat if it really is one."""
    cadence = find_cadence(payments)
    if not cadence:
        return None
    varies, change = describe_amounts(payments)
    if varies and (len(payments) < 4 or cadence.days < 28):
        return None  # weekly shopping, not a subscription
    if change:
        low, high = sorted(change[:2])
        if high > low * (Decimal("1.4") if len(payments) < 3 else 3):
            return None
    grace = max(4, cadence.days // 4) if cadence.days < 300 else 20
    active = until - payments[-1].date <= timedelta(days=cadence.high + grace)
    return Repeat(name, cadence, payments, varies, active, change)


def split_by_amount(payments):
    """Separate several subscriptions billed by one company.

    Each price starts as its own run. A run that begins about when another
    ends is the same subscription after a price change.
    """
    by_amount = defaultdict(list)
    for p in payments:
        by_amount[p.amount].append(p)
    runs = sorted((r for r in by_amount.values() if len(r) > 1), key=lambda r: r[0].date)
    joined = []
    for run in runs:
        for earlier in joined:
            low, high = sorted((earlier[-1].amount, run[0].amount))
            if earlier[-1].date < run[0].date and high <= low * Decimal("1.5") and find_cadence(earlier + run):
                earlier.extend(run)
                break
        else:
            joined.append(list(run))
    return joined


def find_repeats(payments, until):
    groups = defaultdict(list)
    for p in sorted(payments, key=lambda p: p.date):
        groups[tuple(merchant_words(p.description))].append(p)
    found = []
    for words, group in groups.items():
        name = " ".join(w if len(w) <= 2 else w.capitalize() for w in words)
        whole = check(group, name, until)
        runs = [whole] if whole else [check(r, name, until) for r in split_by_amount(group)]
        found += [r for r in runs if r]
    return sorted(found, key=lambda r: (-r.yearly, r.name))


# ---------------------------------------------------------------- showing


def show_date(d):
    return f"{d.day} {d:%b %Y}"


class Style:
    def __init__(self, on):
        self.on = on

    def __call__(self, text, *codes):
        return f"\033[{';'.join(map(str, codes))}m{text}\033[0m" if self.on else text


def notes_for(r):
    notes = []
    if r.change:
        old, new, when = r.change
        percent = abs(new - old) / old * 100
        word = "up" if new > old else "down"
        size = "less than 1" if percent < 1 else f"{percent:.0f}"
        notes.append((f"went {word} from {old:,.2f} to {new:,.2f} on {show_date(when)} ({size}%)", word))
    if r.unsure:
        notes.append(("only seen twice, so this one is a guess", "unsure"))
    return notes


def report(repeats, payments, until, files, notes, currency="", style=Style(False)):
    money = lambda a: f"{currency}{a:,.2f}"
    lines = ["", style("  SUB SPOTTER", 1, 96),
             style(f"  {files} | {len(payments)} payments | "
                   f"{show_date(payments[0].date)} to {show_date(until)}", 90)]

    def table(title, items, last_heading, last_value, colour):
        if not items:
            return
        lines.extend(["", style(f"  {title}", 1, colour)])
        lines.append(style(f"  {'Payment':<26}{'How often':<15}{'Amount':>11}   {'Last paid':<13}{last_heading:>12}", 90))
        for r in items:
            name = r.name if len(r.name) <= 25 else r.name[:22] + "..."
            amount = ("~" if r.varies else "") + money(r.typical)
            lines.append(f"  {name:<26}{r.cadence.label:<15}{amount:>11}   "
                         f"{show_date(r.last.date):<13}{last_value(r):>12}")
            for text, kind in notes_for(r):
                lines.append(style(f"    {text}", {"up": 93, "down": 92}.get(kind, 90)))

    active = [r for r in repeats if r.active]
    yearly = lambda r: money(r.yearly)
    table("SAME AMOUNT EACH TIME", [r for r in active if not r.varies], "Per year", yearly, 97)
    table("AMOUNT CHANGES (average shown)", [r for r in active if r.varies], "Per year", yearly, 97)
    table("LOOKS LIKE IT STOPPED", [r for r in repeats if not r.active], "Times paid",
          lambda r: str(len(r.payments)), 97)
    lines.append("")
    if active:
        total = sum(r.yearly for r in active)
        lines.append(style(f"  {len(active)} still running, about {money(total)} a year "
                           f"({money(total / 12)} a month)", 1, 92))
    elif repeats:
        lines.append("  Nothing that repeats is still running.")
    else:
        lines.append("  No repeating payments found. Three months of statements or more works best.")
    lines.extend(style(f"  Note: {n}", 90) for n in notes)
    lines.append("")
    return "\n".join(lines)


def save_csv(path, repeats):
    def safe(text):  # stop spreadsheets running a name as a formula
        return "'" + text if text[:1] in "=+-@" else text

    try:
        with open(path, "x", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Payment", "How often", "Amount", "Amount varies", "Per year",
                        "First paid", "Last paid", "Times paid", "Status"])
            for r in repeats:
                w.writerow([safe(r.name), r.cadence.label, r.typical, "yes" if r.varies else "no", r.yearly,
                            r.payments[0].date, r.last.date, len(r.payments),
                            "running" if r.active else "stopped"])
    except FileExistsError:
        raise StatementError(f"'{path}' already exists. Choose another name so nothing is overwritten.") from None
    except OSError as e:
        raise StatementError(f"Couldn't save '{path}': {e.strerror}.") from None


def build_parser():
    p = argparse.ArgumentParser(
        prog="sub_spotter.py",
        description="Find the payments that keep repeating in your bank statement. "
                    "Your files are read on this computer and never sent anywhere.")
    p.add_argument("files", nargs="+", metavar="statement.csv", help="one or more CSV exports from your bank")
    p.add_argument("--currency", default="", metavar="SIGN", help="sign to show before amounts, such as £ or $")
    p.add_argument("--ignore", action="append", default=[], metavar="NAME",
                   help="leave out payments with this in the name (can be repeated)")
    p.add_argument("--save", metavar="FILE", help="also save the list as a new CSV file")
    g = p.add_argument_group("if your bank's file isn't read correctly")
    order = g.add_mutually_exclusive_group()
    order.add_argument("--day-first", action="store_const", const="day", dest="order", help="03/04 is 3 April")
    order.add_argument("--month-first", action="store_const", const="month", dest="order", help="03/04 is March 4")
    g.add_argument("--spending", choices=["negative", "positive"], help="how money going out is shown")
    for role in ROLES[:5]:
        g.add_argument(f"--{role}-col", metavar="COLUMN", help=f"heading or number of the {role} column")
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    colour = not os.environ.get("NO_COLOR") and (bool(os.environ.get("FORCE_COLOR")) or sys.stdout.isatty())
    if colour and os.name == "nt":
        os.system("")  # switches on colours in older Windows consoles
    try:
        statements, notes, until = [], [], date.min
        columns = {role: getattr(args, f"{role}_col") for role in ROLES[:5]}
        for path in args.files:
            payments, latest, more = load_statement(path, columns, args.order, args.spending)
            statements.append(payments)
            notes += more
            until = max(until, latest)
        payments = combine(statements)
        if not payments:
            raise StatementError("No money going out was found. Try --spending positive.")
        ignored = [w.lower() for w in args.ignore if w.strip()]
        kept = [p for p in payments if not any(w in p.description.lower() for w in ignored)]
        repeats = find_repeats(kept, until)
        files = Path(args.files[0]).name if len(args.files) == 1 else f"{len(args.files)} files"
        print(report(repeats, payments, until, files, notes, args.currency, Style(colour)))
        if args.save:
            save_csv(args.save, repeats)
            print(f"  Saved to {args.save}\n")
    except StatementError as e:
        print(f"Sorry: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
