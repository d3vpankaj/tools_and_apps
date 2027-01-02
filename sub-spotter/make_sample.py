"""Writes sample_statement.csv. Every company and payment in it is made up."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(7)
START, END = date(2025, 11, 1), date(2026, 12, 31)
rows = []


def add(day, text, amount):
    if START <= day <= END:
        rows.append((day, text, f"{amount:.2f}"))


def months():
    year, month = START.year, START.month
    while (year, month) <= (END.year, END.month):
        yield year, month
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


for year, month in months():
    day = lambda d: date(year, month, d) + timedelta(days=rng.choice([0, 0, 0, 1]))
    ref = rng.randint(1000, 9999)
    when = (year, month)
    add(day(1), f"SALARY NORTHWIND LTD {ref}", 2450)
    add(day(3), f"CARD PAYMENT TO STREAMBOX.COM {ref}", -10.99 if when < (2026, 7) else -12.99)
    add(day(5), f"DIRECT DEBIT FERNHILL GYM REF {ref}", -32)
    add(day(9), f"TUNELOFT *{ref}X", -9.99)
    add(day(12), f"DIRECT DEBIT BRIGHTWATT ENERGY {ref}", -rng.uniform(48, 118))
    add(day(15), "PIXELCLOUD STORAGE 200GB", -2.49)
    add(day(21), "PIXELCLOUD STORAGE 2TB", -7.99)
    if when < (2026, 6):
        add(day(18), f"CARD PAYMENT TO MEALKRATE {ref}", -24.50)
add(date(2025, 11, 20), "CARD PAYMENT TO SAFEPASS ANNUAL 8841", -29.99)
add(date(2026, 11, 20), "CARD PAYMENT TO SAFEPASS ANNUAL 2093", -35.99)

day = START
while day <= END:
    if rng.random() < 0.38:
        add(day, f"GREENLEAF GROCERS {rng.randint(100, 999)}", -rng.uniform(6, 74))
    if rng.random() < 0.2:
        add(day, "CORNER CUP COFFEE", -rng.choice([2.8, 3.2, 3.6, 5.9]))
    if rng.random() < 0.1:
        add(day, f"CITY TRANSIT {rng.randint(10000, 99999)}", -rng.choice([2.4, 4.8, 7.5]))
    if rng.random() < 0.04:
        add(day, rng.choice(["PAPER LANTERN BOOKS", "HARBOUR PIZZA", "TINKER HARDWARE"]), -rng.uniform(8, 60))
    day += timedelta(days=1)

rows.sort(key=lambda r: r[0])
with open(Path(__file__).with_name("sample_statement.csv"), "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["Date", "Description", "Amount"])
    writer.writerows((d.strftime("%d/%m/%Y"), t, a) for d, t, a in rows)
