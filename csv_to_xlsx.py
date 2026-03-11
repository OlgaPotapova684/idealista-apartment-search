#!/usr/bin/env python3
"""Создаёт idealista_ranked.xlsx из idealista_ranked.csv без внешних библиотек (только стандартная библиотека)."""

import csv
import zipfile
import xml.etree.ElementTree as ET
from xml.dom import minidom
import os

def escape(s):
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )

def build_xlsx(csv_path, xlsx_path):
    with open(csv_path, "r", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    # Collect all cell values for shared strings (order of first appearance)
    seen = {}
    shared = []
    for row in rows:
        for v in row:
            if v not in seen:
                seen[v] = len(shared)
                shared.append(v)

    col_letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    def col_ref(c):
        return col_letters[c] if c < 26 else col_letters[c // 26 - 1] + col_letters[c % 26]

    # Sheet1: rows and cells (shared string refs)
    sheet_rows = []
    for r, row in enumerate(rows):
        sheet_rows.append((r + 1, row))

    sheet_xml_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
        '<sheetData>',
    ]
    for row_idx, row in sheet_rows:
        sheet_xml_parts.append('<row r="%d">' % row_idx)
        for c_idx, val in enumerate(row):
            ref = col_ref(c_idx) + str(row_idx)
            sid = seen[val]
            sheet_xml_parts.append('<c r="%s" t="s"><v>%d</v></c>' % (ref, sid))
        sheet_xml_parts.append("</row>")
    sheet_xml_parts.append("</sheetData>")
    sheet_xml_parts.append("</worksheet>")
    sheet_xml = "\n".join(sheet_xml_parts)

    # Shared strings
    sst_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="%d" uniqueCount="%d">' % (len(shared), len(shared)),
    ]
    for s in shared:
        escaped = escape(s)
        if "\n" in s or s != s.strip():
            sst_parts.append('<si><t xml:space="preserve">%s</t></si>' % escaped)
        else:
            sst_parts.append("<si><t>%s</t></si>" % escaped)
    sst_parts.append("</sst>")
    sst_xml = "\n".join(sst_parts)

    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""

    rels_dot = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

    workbook_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

    workbook_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets>
<sheet name="Idealista" sheetId="1" r:id="rId1"/>
</sheets>
</workbook>"""

    styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="1"><font/></fonts>
<fills count="1"><fill><patternFill patternType="none"/></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>
</styleSheet>"""

    with zipfile.ZipFile(xlsx_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels_dot)
        z.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        z.writestr("xl/workbook.xml", workbook_xml)
        z.writestr("xl/worksheets/sheet1.xml", sheet_xml)
        z.writestr("xl/sharedStrings.xml", sst_xml)
        z.writestr("xl/styles.xml", styles_xml)

if __name__ == "__main__":
    base = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(base, "idealista_ranked.csv")
    xlsx_path = os.path.join(base, "idealista_ranked.xlsx")
    build_xlsx(csv_path, xlsx_path)
    print("Создан файл:", xlsx_path)
