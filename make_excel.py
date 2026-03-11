#!/usr/bin/env python3
"""Создаёт idealista_ranked.xlsx из idealista_ranked.csv (нужен openpyxl: pip install openpyxl)."""

import csv
import sys

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment
    from openpyxl.utils import get_column_letter
except ImportError:
    print("Установите openpyxl: pip install openpyxl", file=sys.stderr)
    sys.exit(1)

def main():
    path_csv = "idealista_ranked.csv"
    path_xlsx = "idealista_ranked.xlsx"

    with open(path_csv, "r", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    wb = Workbook()
    ws = wb.active
    ws.title = "Idealista"

    headers = rows[0]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top")

    for r, row in enumerate(rows[1:], 2):
        for c, val in enumerate(row, 1):
            cell = ws.cell(row=r, column=c, value=val)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if c == 1 and val.startswith("http"):
                cell.hyperlink = val
                cell.font = Font(color="0563C1", underline="single")

    ws.column_dimensions["A"].width = 52
    ws.column_dimensions["B"].width = 48
    ws.column_dimensions["C"].width = 10
    ws.column_dimensions["D"].width = 28
    ws.column_dimensions["E"].width = 14
    ws.column_dimensions["F"].width = 28
    ws.column_dimensions["G"].width = 50

    wb.save(path_xlsx)
    print("Создан файл:", path_xlsx)

if __name__ == "__main__":
    main()
