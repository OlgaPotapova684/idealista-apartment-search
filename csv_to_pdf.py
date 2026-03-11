#!/usr/bin/env python3
"""Конвертирует CSV в PDF (таблица). Использование: python csv_to_pdf.py input.csv output.pdf"""

import csv
import sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle

def csv_to_pdf(csv_path, pdf_path, max_cell_chars=60):
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        data_rows = list(reader)
    ncols = max(len(header), max((len(r) for r in data_rows), default=0))
    header = list(header) + [""] * (ncols - len(header))
    rows = [header]
    for row in data_rows:
        if not row:
            continue
        row = list(row) + [""] * (ncols - len(row))
        row = [(str(c)[:max_cell_chars] + "…" if len(str(c)) > max_cell_chars else str(c)).replace("\n", " ") for c in row]
        rows.append(row)
    if len(rows) < 2:
        rows.append([""] * ncols)
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("WORDWRAP", (0, 0), (-1, -1), True),
    ]))
    doc = SimpleDocTemplate(pdf_path, pagesize=landscape(A4), leftMargin=1*cm, rightMargin=1*cm, topMargin=1*cm, bottomMargin=1*cm)
    doc.build([table])
    print("Сохранено:", pdf_path)

if __name__ == "__main__":
    csv_path = sys.argv[1] if len(sys.argv) > 1 else None
    pdf_path = sys.argv[2] if len(sys.argv) > 2 else None
    if not csv_path or not pdf_path:
        print("Использование: python csv_to_pdf.py input.csv output.pdf")
        sys.exit(1)
    csv_to_pdf(csv_path, pdf_path)
