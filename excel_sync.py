"""
Two-way Excel (.xlsx) synchronization for Neema Shop.
Supports the 4 core operational sheets:
  - Products
  - Purchases
  - Daily Sales
  - Collected Money

Implemented with Python's standard library (zipfile + ElementTree + sqlite3)
so it works seamlessly in any Python environment and PyInstaller builds with
zero extra third-party dependencies.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape
import zipfile


SHEET_NAMES = ("Products", "Purchases", "Daily Sales", "Collected Money")

MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"

BUILTIN_DATE_FMT_IDS = {14, 15, 16, 17, 18, 19, 20, 21, 22, 45, 46, 47}


def _clean_xml_text(value) -> str:
    if value is None:
        return ""
    s = str(value)
    # Strip invalid XML 1.0 control characters (keep \t, \n, \r)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)


def _col_letter(idx_zero_based: int) -> str:
    n = idx_zero_based + 1
    out = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out.append(chr(ord("A") + rem))
    return "".join(reversed(out))


def _col_index_from_ref(cell_ref: str) -> int:
    m = re.match(r"^([A-Za-z]+)", cell_ref or "")
    if not m:
        return 0
    col = 0
    for ch in m.group(1).upper():
        col = col * 26 + (ord(ch) - ord("A") + 1)
    return col - 1


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _excel_serial_to_iso(serial_val: float) -> str:
    days = int(serial_val)
    # Excel 1900 leap-year bug: serial 60 was 1900-02-29 (non-existent)
    if days < 60:
        base = date(1899, 12, 31)
    else:
        base = date(1899, 12, 30)
    return (base + timedelta(days=days)).isoformat()


def _parse_date_str(raw) -> str:
    if raw is None or raw == "":
        return ""
    if isinstance(raw, (int, float)):
        if 20000 <= float(raw) <= 80000:
            return _excel_serial_to_iso(float(raw))
        return ""
    s = str(raw).strip()
    if not s:
        return ""
    # Handle numeric string serial from Excel
    if re.fullmatch(r"\d+(\.\d+)?", s):
        num = float(s)
        if 20000 <= num <= 80000:
            return _excel_serial_to_iso(num)
    # Strip trailing time portion e.g. '2026-12-04 00:00:00'
    s_date = s.split(" ")[0].split("T")[0].strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s_date, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def _to_float(val, default=0.0) -> float:
    if val is None or val == "":
        return default
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", "")
    s = re.sub(r"^(KSh|KES)\s*", "", s, flags=re.IGNORECASE).strip()
    if not s:
        return default
    try:
        return float(s)
    except ValueError:
        return default


def _to_int(val, default=0) -> int:
    if val is None or val == "":
        return default
    return int(round(_to_float(val, float(default))))


def _to_bool_int(val) -> int:
    if isinstance(val, bool):
        return 1 if val else 0
    if isinstance(val, (int, float)):
        return 1 if float(val) != 0 else 0
    s = str(val or "").strip().lower()
    return 1 if s in ("1", "yes", "y", "true", "paid", "cash") else 0


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h or "").strip().lower()).strip("_")


# ==================== OOXML (.xlsx) WRITER ====================

def _build_xlsx_bytes(sheets_spec: list[dict]) -> bytes:
    """
    sheets_spec: list of dicts:
      {
        "name": str,
        "headers": [str, ...],
        "col_types": ["id"|"text"|"date"|"money"|"int", ...],
        "col_widths": [float, ...],
        "rows": [[val, ...], ...]
      }
    """
    import io

    shared_strings: list[str] = []
    shared_map: dict[str, int] = {}

    def intern_str(s: str) -> int:
        cleaned = _clean_xml_text(s)
        idx = shared_map.get(cleaned)
        if idx is None:
            idx = len(shared_strings)
            shared_strings.append(cleaned)
            shared_map[cleaned] = idx
        return idx

    # Build worksheet XMLs first so shared_strings is complete
    sheet_xmls: list[bytes] = []
    for spec in sheets_spec:
        headers = spec["headers"]
        col_types = spec["col_types"]
        col_widths = spec["col_widths"]
        rows = spec["rows"]
        last_col = _col_letter(len(headers) - 1)
        last_row = max(1, len(rows) + 1)

        parts = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            f'<worksheet xmlns="{MAIN_NS}">',
            '<sheetViews><sheetView workbookViewId="0">'
            '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
            "</sheetView></sheetViews>",
            "<cols>",
        ]
        for idx, w in enumerate(col_widths, start=1):
            parts.append(f'<col min="{idx}" max="{idx}" width="{w:.1f}" customWidth="1"/>')
        parts.append("</cols><sheetData>")

        # Header row (row 1, style s="1")
        parts.append('<row r="1" ht="24" customHeight="1">')
        for c_idx, h in enumerate(headers):
            ref = f"{_col_letter(c_idx)}1"
            s_idx = intern_str(h)
            parts.append(f'<c r="{ref}" t="s" s="1"><v>{s_idx}</v></c>')
        parts.append("</row>")

        # Data rows
        style_map = {"id": 2, "money": 3, "int": 4, "date": 5, "text": 0}
        for r_idx, row in enumerate(rows, start=2):
            parts.append(f'<row r="{r_idx}">')
            for c_idx, val in enumerate(row):
                ref = f"{_col_letter(c_idx)}{r_idx}"
                ctype = col_types[c_idx]
                style = style_map.get(ctype, 0)
                if val is None or val == "":
                    parts.append(f'<c r="{ref}" s="{style}"/>')
                elif ctype in ("id", "int", "money") and isinstance(val, (int, float)) and not isinstance(val, bool):
                    parts.append(f'<c r="{ref}" s="{style}"><v>{val}</v></c>')
                else:
                    s_idx = intern_str(str(val))
                    parts.append(f'<c r="{ref}" t="s" s="{style}"><v>{s_idx}</v></c>')
            parts.append("</row>")

        parts.append("</sheetData>")
        parts.append(f'<autoFilter ref="A1:{last_col}{last_row}"/>')
        parts.append("</worksheet>")
        sheet_xmls.append("".join(parts).encode("utf-8"))

    # Build sharedStrings.xml
    ss_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        f'<sst xmlns="{MAIN_NS}" count="{len(shared_strings)}" uniqueCount="{len(shared_strings)}">',
    ]
    for s in shared_strings:
        preserve = ' xml:space="preserve"' if (s.startswith(" ") or s.endswith(" ") or "\n" in s) else ""
        ss_parts.append(f"<si><t{preserve}>{xml_escape(s)}</t></si>")
    ss_parts.append("</sst>")
    ss_xml = "".join(ss_parts).encode("utf-8")

    # Build styles.xml
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<styleSheet xmlns="{MAIN_NS}">'
        '<fonts count="3">'
        '<font><sz val="11"/><name val="Calibri"/><color rgb="FF0F172A"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/><color rgb="FFFFFFFF"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/><color rgb="FF1E293B"/></font>'
        "</fonts>"
        '<fills count="4">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1E3A8A"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF1F5F9"/></patternFill></fill>'
        "</fills>"
        '<borders count="2">'
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
        '<border>'
        '<left style="thin"><color rgb="FFCBD5E1"/></left>'
        '<right style="thin"><color rgb="FFCBD5E1"/></right>'
        '<top style="thin"><color rgb="FFCBD5E1"/></top>'
        '<bottom style="thin"><color rgb="FFCBD5E1"/></bottom>'
        "<diagonal/>"
        "</border>"
        "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="6">'
        # 0: text
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>'
        # 1: header
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        # 2: id
        '<xf numFmtId="1" fontId="2" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        # 3: money (#,##0.00)
        '<xf numFmtId="4" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 4: numeric/qty
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 5: date/centered
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    ).encode("utf-8")

    # Content_Types
    ct_overrides = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>',
    ]
    for i in range(1, len(sheets_spec) + 1):
        ct_overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(ct_overrides)
        + "</Types>"
    ).encode("utf-8")

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{PKG_REL_NS}">'
        f'<Relationship Id="rId1" Type="{REL_NS}/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    ).encode("utf-8")

    wb_sheets = []
    wb_rels = []
    for i, spec in enumerate(sheets_spec, start=1):
        wb_sheets.append(f'<sheet name="{xml_escape(spec["name"])}" sheetId="{i}" r:id="rId{i}"/>')
        wb_rels.append(f'<Relationship Id="rId{i}" Type="{REL_NS}/worksheet" Target="worksheets/sheet{i}.xml"/>')
    n = len(sheets_spec)
    wb_rels.append(f'<Relationship Id="rId{n + 1}" Type="{REL_NS}/styles" Target="styles.xml"/>')
    wb_rels.append(f'<Relationship Id="rId{n + 2}" Type="{REL_NS}/sharedStrings" Target="sharedStrings.xml"/>')

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{MAIN_NS}" xmlns:r="{REL_NS}">'
        "<sheets>" + "".join(wb_sheets) + "</sheets>"
        "</workbook>"
    ).encode("utf-8")

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{PKG_REL_NS}">' + "".join(wb_rels) + "</Relationships>"
    ).encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/sharedStrings.xml", ss_xml)
        for i, sx in enumerate(sheet_xmls, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", sx)
    return buf.getvalue()


# ==================== OOXML (.xlsx) READER ====================

def _is_date_format_code(fmt_code: str) -> bool:
    if not fmt_code:
        return False
    # Remove literal quoted sections and color tokens
    cleaned = re.sub(r'"[^"]*"', "", fmt_code)
    cleaned = re.sub(r"\[[^\]]*\]", "", cleaned)
    low = cleaned.lower()
    return ("y" in low or "d" in low) and ("#" not in low and "0.0" not in low)


def _read_xlsx_sheets(xlsx_path: Path) -> dict[str, tuple[list[str], list[list]]]:
    """
    Reads an .xlsx file into {sheet_name: (headers, rows)}.
    Preserves empty cells by cell coordinate and converts Excel serial dates
    to ISO YYYY-MM-DD strings when cell style uses a date format.
    """
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        names_set = set(zf.namelist())

        # 1. Shared strings
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in names_set:
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall(f"{{{MAIN_NS}}}si"):
                t_el = si.find(f"{{{MAIN_NS}}}t")
                if t_el is not None:
                    shared_strings.append(t_el.text or "")
                else:
                    parts = []
                    for r_el in si.findall(f"{{{MAIN_NS}}}r"):
                        rt = r_el.find(f"{{{MAIN_NS}}}t")
                        if rt is not None and rt.text:
                            parts.append(rt.text)
                    shared_strings.append("".join(parts))

        # 2. Styles (to detect Excel serial dates)
        date_xf_indices: set[int] = set()
        if "xl/styles.xml" in names_set:
            st_root = ET.fromstring(zf.read("xl/styles.xml"))
            custom_date_fmts: set[int] = set()
            num_fmts = st_root.find(f"{{{MAIN_NS}}}numFmts")
            if num_fmts is not None:
                for nf in num_fmts.findall(f"{{{MAIN_NS}}}numFmt"):
                    try:
                        fid = int(nf.attrib.get("numFmtId", "-1"))
                    except ValueError:
                        continue
                    if _is_date_format_code(nf.attrib.get("formatCode", "")):
                        custom_date_fmts.add(fid)

            cell_xfs = st_root.find(f"{{{MAIN_NS}}}cellXfs")
            if cell_xfs is not None:
                for xf_idx, xf in enumerate(cell_xfs.findall(f"{{{MAIN_NS}}}xf")):
                    try:
                        fid = int(xf.attrib.get("numFmtId", "0"))
                    except ValueError:
                        fid = 0
                    if fid in BUILTIN_DATE_FMT_IDS or fid in custom_date_fmts:
                        date_xf_indices.add(xf_idx)

        # 3. Workbook + rels -> map sheet name to zip path
        rel_map: dict[str, str] = {}
        if "xl/_rels/workbook.xml.rels" in names_set:
            rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            for rel in rels_root:
                rid = rel.attrib.get("Id", "")
                target = rel.attrib.get("Target", "").lstrip("/")
                if not target.startswith("xl/"):
                    target = f"xl/{target}"
                rel_map[rid] = target

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        sheets_el = wb_root.find(f"{{{MAIN_NS}}}sheets")
        result: dict[str, tuple[list[str], list[list]]] = {}
        if sheets_el is None:
            return result

        for sh in sheets_el.findall(f"{{{MAIN_NS}}}sheet"):
            sh_name = sh.attrib.get("name", "")
            rid = sh.attrib.get(f"{{{REL_NS}}}id", "")
            target_path = rel_map.get(rid, "")
            if not target_path or target_path not in names_set:
                continue

            ws_root = ET.fromstring(zf.read(target_path))
            sd = ws_root.find(f"{{{MAIN_NS}}}sheetData")
            if sd is None:
                result[sh_name] = ([], [])
                continue

            parsed_rows: list[list] = []
            max_cols = 0
            for row_el in sd.findall(f"{{{MAIN_NS}}}row"):
                row_dict: dict[int, object] = {}
                for c_el in row_el.findall(f"{{{MAIN_NS}}}c"):
                    ref = c_el.attrib.get("r", "")
                    col_i = _col_index_from_ref(ref) if ref else (max(row_dict.keys()) + 1 if row_dict else 0)
                    ctype = c_el.attrib.get("t", "")
                    try:
                        s_xf = int(c_el.attrib.get("s", "-1"))
                    except ValueError:
                        s_xf = -1

                    val = None
                    if ctype == "s":
                        v_el = c_el.find(f"{{{MAIN_NS}}}v")
                        if v_el is not None and v_el.text is not None:
                            ss_i = int(v_el.text)
                            val = shared_strings[ss_i] if 0 <= ss_i < len(shared_strings) else ""
                    elif ctype == "inlineStr":
                        is_el = c_el.find(f"{{{MAIN_NS}}}is")
                        if is_el is not None:
                            t_el = is_el.find(f"{{{MAIN_NS}}}t")
                            if t_el is not None:
                                val = t_el.text or ""
                            else:
                                val = "".join((rt.text or "") for r_el in is_el.findall(f"{{{MAIN_NS}}}r") for rt in [r_el.find(f"{{{MAIN_NS}}}t")] if rt is not None)
                    elif ctype == "str":
                        v_el = c_el.find(f"{{{MAIN_NS}}}v")
                        val = (v_el.text or "") if v_el is not None else ""
                    elif ctype == "b":
                        v_el = c_el.find(f"{{{MAIN_NS}}}v")
                        val = (v_el.text == "1") if v_el is not None else False
                    elif ctype == "e":
                        val = ""
                    else:
                        v_el = c_el.find(f"{{{MAIN_NS}}}v")
                        if v_el is not None and v_el.text is not None:
                            raw_txt = v_el.text.strip()
                            try:
                                num_val = float(raw_txt)
                                if s_xf in date_xf_indices and 20000 <= num_val <= 80000:
                                    val = _excel_serial_to_iso(num_val)
                                elif num_val.is_integer():
                                    val = int(num_val)
                                else:
                                    val = num_val
                            except ValueError:
                                val = raw_txt

                    row_dict[col_i] = val
                    if col_i + 1 > max_cols:
                        max_cols = col_i + 1

                if row_dict:
                    row_arr = [row_dict.get(i, None) for i in range(max_cols)]
                    parsed_rows.append(row_arr)
                else:
                    parsed_rows.append([])

            if not parsed_rows:
                result[sh_name] = ([], [])
                continue

            headers = [str(h or "").strip() for h in parsed_rows[0]]
            data_rows = []
            for r in parsed_rows[1:]:
                padded = r + [None] * (len(headers) - len(r))
                if any(v is not None and str(v).strip() != "" for v in padded):
                    data_rows.append(padded[:len(headers)])
            result[sh_name] = (headers, data_rows)

        return result


# ==================== SYNC STATE MANAGEMENT ====================

def default_excel_path(db_path: Path) -> Path:
    return Path(db_path).resolve().parent / "neema_shop.xlsx"


def _state_file_path(db_path: Path) -> Path:
    return Path(db_path).resolve().parent / "excel_sync_state.json"


def load_sync_state(db_path: Path) -> dict:
    sf = _state_file_path(db_path)
    if sf.exists():
        try:
            return json.loads(sf.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_sync_state(db_path: Path, state: dict):
    sf = _state_file_path(db_path)
    sf.parent.mkdir(parents=True, exist_ok=True)
    sf.write_text(json.dumps(state, indent=2), encoding="utf-8")


# ==================== EXPORT: SQLITE -> EXCEL ====================

def export_db_to_excel(db_path: Path, xlsx_path: Path | None = None) -> tuple[bool, str]:
    """
    Exports Products, Purchases, Daily Sales, and Collected Money from SQLite
    into data/neema_shop.xlsx using an atomic temp-file swap.
    Returns (True, message) or (False, reason).
    """
    db_path = Path(db_path)
    xlsx_path = Path(xlsx_path) if xlsx_path else default_excel_path(db_path)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)

    c = sqlite3.connect(db_path, timeout=30.0)
    c.row_factory = sqlite3.Row
    try:
        prod_rows = c.execute("""
            SELECT id, name, category, bp, sp, stock, pack_size, reorder_level, notes
            FROM products
            ORDER BY name ASC
        """).fetchall()

        pur_rows = c.execute("""
            SELECT pu.id, pu.purchase_date, p.name AS product_name, pu.supplier,
                   pu.qty, pu.bp, pu.total, COALESCE(pu.paid_from_cash, 0) AS paid_from_cash,
                   pu.notes, pu.receipt
            FROM purchases pu
            JOIN products p ON p.id = pu.product_id
            ORDER BY pu.purchase_date DESC, pu.id DESC
        """).fetchall()

        sales_rows = c.execute("""
            SELECT id, sales_date, cash, COALESCE(stock_spent, 0) AS stock_spent, mpesa, total
            FROM daily_sales
            ORDER BY sales_date DESC
        """).fetchall()

        cm_rows = c.execute("""
            SELECT id, deposit_date, cash_collected, mpesa_sales, total_collected, notes
            FROM collected_money
            ORDER BY deposit_date DESC
        """).fetchall()
    finally:
        c.close()

    sheets_spec = [
        {
            "name": "Products",
            "headers": ["id", "name", "category", "bp", "sp", "stock", "pack_size", "reorder_level", "notes"],
            "col_types": ["id", "text", "text", "money", "money", "int", "int", "int", "text"],
            "col_widths": [8, 34, 18, 13, 13, 12, 12, 14, 28],
            "rows": [
                [
                    int(r["id"]),
                    r["name"] or "",
                    r["category"] or "",
                    round(float(r["bp"] or 0), 2),
                    round(float(r["sp"] or 0), 2),
                    round(float(r["stock"] or 0), 2),
                    int(r["pack_size"] or 1),
                    round(float(r["reorder_level"] or 0), 2),
                    r["notes"] or "",
                ]
                for r in prod_rows
            ],
        },
        {
            "name": "Purchases",
            "headers": ["id", "purchase_date", "product_name", "supplier", "qty", "bp", "total", "paid_from_cash", "notes", "receipt"],
            "col_types": ["id", "date", "text", "text", "int", "money", "money", "date", "text", "text"],
            "col_widths": [8, 15, 34, 20, 11, 13, 15, 16, 26, 22],
            "rows": [
                [
                    int(r["id"]),
                    r["purchase_date"] or "",
                    r["product_name"] or "",
                    r["supplier"] or "",
                    round(float(r["qty"] or 0), 2),
                    round(float(r["bp"] or 0), 2),
                    round(float(r["total"] or 0), 2),
                    "YES" if int(r["paid_from_cash"] or 0) == 1 else "NO",
                    r["notes"] or "",
                    r["receipt"] or "",
                ]
                for r in pur_rows
            ],
        },
        {
            "name": "Daily Sales",
            "headers": ["id", "sales_date", "cash", "stock_spent", "mpesa", "total"],
            "col_types": ["id", "date", "money", "money", "money", "money"],
            "col_widths": [8, 15, 16, 16, 16, 16],
            "rows": [
                [
                    int(r["id"]),
                    r["sales_date"] or "",
                    round(float(r["cash"] or 0), 2),
                    round(float(r["stock_spent"] or 0), 2),
                    round(float(r["mpesa"] or 0), 2),
                    round(float(r["total"] or 0), 2),
                ]
                for r in sales_rows
            ],
        },
        {
            "name": "Collected Money",
            "headers": ["id", "deposit_date", "cash_collected", "mpesa_sales", "total_collected", "notes"],
            "col_types": ["id", "date", "money", "money", "money", "text"],
            "col_widths": [8, 15, 17, 17, 17, 32],
            "rows": [
                [
                    int(r["id"]),
                    r["deposit_date"] or "",
                    round(float(r["cash_collected"] or 0), 2),
                    round(float(r["mpesa_sales"] or 0), 2),
                    round(float(r["total_collected"] or 0), 2),
                    r["notes"] or "",
                ]
                for r in cm_rows
            ],
        },
    ]

    xlsx_bytes = _build_xlsx_bytes(sheets_spec)
    tmp_path = xlsx_path.with_name(f".{xlsx_path.stem}.tmp.xlsx")
    try:
        tmp_path.write_bytes(xlsx_bytes)
        os.replace(tmp_path, xlsx_path)
    except PermissionError:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except Exception:
            pass
        return False, "Excel file is currently open/locked. Close Excel to finish exporting."
    except Exception as e:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except Exception:
            pass
        return False, f"Failed to write Excel file: {e}"

    sha = _sha256_file(xlsx_path)
    stat = xlsx_path.stat()
    save_sync_state(db_path, {
        "xlsx_sha256": sha,
        "xlsx_mtime": stat.st_mtime,
        "last_exported_at": datetime.now().isoformat(timespec="seconds"),
    })
    return True, f"Exported {len(prod_rows)} products, {len(pur_rows)} purchases, {len(sales_rows)} sales, {len(cm_rows)} collected money rows."


# ==================== IMPORT: EXCEL -> SQLITE ====================

def _row_to_dict(headers: list[str], row: list) -> dict[str, object]:
    out: dict[str, object] = {}
    for idx, h in enumerate(headers):
        key = _norm_header(h)
        if key:
            out[key] = row[idx] if idx < len(row) else None
    return out


def _sync_daily_sales_stock_spent_in_conn(c: sqlite3.Connection, dates: set[str]):
    for d in dates:
        if not d:
            continue
        tot_spent = float(
            c.execute(
                "SELECT COALESCE(SUM(total), 0) FROM purchases WHERE purchase_date=? AND paid_from_cash=1",
                (d,),
            ).fetchone()[0] or 0.0
        )
        rec = c.execute(
            "SELECT cash, mpesa FROM daily_sales WHERE sales_date=?",
            (d,),
        ).fetchone()
        if rec:
            cash = float(rec[0] or 0.0)
            mpesa = float(rec[1] or 0.0)
            new_tot = cash + tot_spent + mpesa
            if tot_spent == 0 and cash == 0 and mpesa == 0:
                c.execute("DELETE FROM daily_sales WHERE sales_date=?", (d,))
            else:
                c.execute(
                    "UPDATE daily_sales SET stock_spent=?, total=? WHERE sales_date=?",
                    (round(tot_spent, 2), round(new_tot, 2), d),
                )
        elif tot_spent > 0:
            c.execute(
                "INSERT INTO daily_sales (sales_date, cash, stock_spent, mpesa, total) VALUES (?, 0, ?, 0, ?)",
                (d, round(tot_spent, 2), round(tot_spent, 2)),
            )


def import_excel_to_db(db_path: Path, xlsx_path: Path | None = None) -> tuple[bool, dict]:
    """
    Imports edits and new rows from Products, Purchases, Daily Sales, and
    Collected Money sheets in data/neema_shop.xlsx into SQLite.
    Creates a safety backup of the SQLite DB before applying changes.
    Returns (ok, summary_dict).
    """
    db_path = Path(db_path)
    xlsx_path = Path(xlsx_path) if xlsx_path else default_excel_path(db_path)
    if not xlsx_path.exists():
        return False, {"error": f"Excel file not found: {xlsx_path}"}

    try:
        sheets = _read_xlsx_sheets(xlsx_path)
    except PermissionError:
        return False, {"locked": True, "error": "Excel file is currently locked while saving. Retry in a moment."}
    except Exception as e:
        return False, {"error": f"Could not read Excel workbook: {e}"}

    # Safety backup before mutating SQLite
    if db_path.exists():
        backup_path = db_path.with_name(f"{db_path.name}.bak_excel_sync")
        try:
            shutil.copy2(db_path, backup_path)
        except Exception:
            pass

    stats = {
        "products_inserted": 0,
        "products_updated": 0,
        "purchases_inserted": 0,
        "purchases_updated": 0,
        "sales_inserted": 0,
        "sales_updated": 0,
        "collected_inserted": 0,
        "collected_updated": 0,
        "warnings": [],
        "total_changes": 0,
    }

    c = sqlite3.connect(db_path, timeout=30.0)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")

    try:
        affected_purchase_dates: set[str] = set()

        # 1. PRODUCTS
        if "Products" in sheets:
            headers, rows = sheets["Products"]
            existing_by_id = {
                int(r["id"]): dict(r)
                for r in c.execute("SELECT id, name, category, bp, sp, stock, pack_size, reorder_level, notes FROM products").fetchall()
            }
            existing_by_exact_name = {
                str(r["name"]).strip(): int(r["id"])
                for r in existing_by_id.values()
                if r["name"]
            }
            existing_by_name = {
                str(r["name"]).strip().lower(): int(r["id"])
                for r in existing_by_id.values()
                if r["name"]
            }
            pur_counts = {
                int(r[0]): int(r[1])
                for r in c.execute("SELECT product_id, COUNT(*) FROM purchases GROUP BY product_id").fetchall()
            }

            for row_idx, raw_row in enumerate(rows, start=2):
                d = _row_to_dict(headers, raw_row)
                name = str(d.get("name") or "").strip()
                if not name:
                    stats["warnings"].append(f"Products row {row_idx}: skipped empty product name.")
                    continue
                category = str(d.get("category") or "").strip()
                bp = round(_to_float(d.get("bp"), 0.0), 2)
                sp = round(_to_float(d.get("sp"), 0.0), 2)
                stock = round(_to_float(d.get("stock"), 0.0), 2)
                pack_size = max(1, _to_int(d.get("pack_size"), 1))
                reorder_level = round(_to_float(d.get("reorder_level"), 0.0), 2)
                notes = str(d.get("notes") or "").strip()

                raw_id = d.get("id")
                pid = _to_int(raw_id, 0) if raw_id not in (None, "") else 0

                target_id = pid if pid in existing_by_id else (existing_by_exact_name.get(name) or existing_by_name.get(name.lower(), 0))
                if target_id:
                    cur_row = existing_by_id[target_id]
                    old_stock = round(float(cur_row["stock"] or 0.0), 2)
                    changed = (
                        (cur_row["name"] or "") != name
                        or (cur_row["category"] or "") != category
                        or round(float(cur_row["bp"] or 0.0), 2) != bp
                        or round(float(cur_row["sp"] or 0.0), 2) != sp
                        or old_stock != stock
                        or int(cur_row["pack_size"] or 1) != pack_size
                        or round(float(cur_row["reorder_level"] or 0.0), 2) != reorder_level
                        or (cur_row["notes"] or "") != notes
                    )
                    if changed:
                        c.execute(
                            """
                            UPDATE products
                            SET name=?, category=?, bp=?, sp=?, stock=?, pack_size=?, reorder_level=?, notes=?
                            WHERE id=?
                            """,
                            (name, category, bp, sp, stock, pack_size, reorder_level, notes, target_id),
                        )
                        # If product uses purchase-cycle stock and stock was directly edited in Excel, record adjustment
                        if abs(stock - old_stock) > 0.001 and pur_counts.get(target_id, 0) > 0:
                            c.execute(
                                """
                                INSERT INTO stock_adjustments(adjustment_date, product_id, old_stock, new_stock, difference, reason)
                                VALUES(?, ?, ?, ?, ?, ?)
                                """,
                                (date.today().isoformat(), target_id, old_stock, stock, round(stock - old_stock, 2), "Edited in Excel"),
                            )
                        stats["products_updated"] += 1
                else:
                    cur = c.execute(
                        """
                        INSERT INTO products(name, category, bp, sp, stock, pack_size, reorder_level, notes)
                        VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (name, category, bp, sp, stock, pack_size, reorder_level, notes),
                    )
                    new_pid = int(cur.lastrowid)
                    existing_by_id[new_pid] = {
                        "id": new_pid, "name": name, "category": category, "bp": bp,
                        "sp": sp, "stock": stock, "pack_size": pack_size,
                        "reorder_level": reorder_level, "notes": notes,
                    }
                    existing_by_exact_name[name] = new_pid
                    existing_by_name[name.lower()] = new_pid
                    stats["products_inserted"] += 1

        # Reload product lookup after Products sheet import (exact match preferred over case-insensitive)
        all_prods = c.execute("SELECT id, name FROM products").fetchall()
        prod_exact_to_id = {
            str(r["name"]).strip(): int(r["id"])
            for r in all_prods
            if r["name"]
        }
        prod_name_to_id = {
            str(r["name"]).strip().lower(): int(r["id"])
            for r in all_prods
            if r["name"]
        }

        # 2. PURCHASES
        if "Purchases" in sheets:
            headers, rows = sheets["Purchases"]
            existing_pur = {
                int(r["id"]): dict(r)
                for r in c.execute(
                    """
                    SELECT pu.id, pu.purchase_date, pu.product_id, p.name AS product_name,
                           pu.supplier, pu.qty, pu.bp, pu.total,
                           COALESCE(pu.paid_from_cash, 0) AS paid_from_cash, pu.notes, pu.receipt
                    FROM purchases pu
                    JOIN products p ON p.id = pu.product_id
                    """
                ).fetchall()
            }

            for row_idx, raw_row in enumerate(rows, start=2):
                d = _row_to_dict(headers, raw_row)
                p_date = _parse_date_str(d.get("purchase_date"))
                prod_name = str(d.get("product_name") or d.get("product") or d.get("item") or "").strip()
                if not p_date or not prod_name:
                    stats["warnings"].append(f"Purchases row {row_idx}: skipped (valid purchase_date and product_name required).")
                    continue

                pid = prod_exact_to_id.get(prod_name) or prod_name_to_id.get(prod_name.lower())
                qty = round(_to_float(d.get("qty"), 0.0), 2)
                bp = round(_to_float(d.get("bp"), 0.0), 2)
                total = round(_to_float(d.get("total"), 0.0), 2)
                if bp <= 0 and qty > 0 and total > 0:
                    bp = round(total / qty, 2)
                elif total <= 0 and qty > 0 and bp > 0:
                    total = round(qty * bp, 2)

                supplier = str(d.get("supplier") or "").strip()
                paid_from_cash = _to_bool_int(d.get("paid_from_cash"))
                notes = str(d.get("notes") or "").strip()
                receipt = str(d.get("receipt") or "").strip()

                if not pid:
                    cur = c.execute(
                        "INSERT INTO products(name, category, bp, sp, stock, pack_size, reorder_level, notes) VALUES(?, '', ?, 0, ?, 1, 0, 'Added via Excel')",
                        (prod_name, bp, qty),
                    )
                    pid = int(cur.lastrowid)
                    prod_exact_to_id[prod_name] = pid
                    prod_name_to_id[prod_name.lower()] = pid
                    stats["products_inserted"] += 1

                raw_id = d.get("id")
                pur_id = _to_int(raw_id, 0) if raw_id not in (None, "") else 0

                if pur_id in existing_pur:
                    cur_row = existing_pur[pur_id]
                    changed = (
                        (cur_row["purchase_date"] or "") != p_date
                        or int(cur_row["product_id"]) != pid
                        or (cur_row["supplier"] or "") != supplier
                        or round(float(cur_row["qty"] or 0.0), 2) != qty
                        or round(float(cur_row["bp"] or 0.0), 2) != bp
                        or round(float(cur_row["total"] or 0.0), 2) != total
                        or int(cur_row["paid_from_cash"] or 0) != paid_from_cash
                        or (cur_row["notes"] or "") != notes
                        or (cur_row["receipt"] or "") != receipt
                    )
                    if changed:
                        old_date = cur_row["purchase_date"]
                        old_paid = int(cur_row["paid_from_cash"] or 0)
                        c.execute(
                            """
                            UPDATE purchases
                            SET purchase_date=?, product_id=?, supplier=?, qty=?, bp=?, total=?,
                                paid_from_cash=?, notes=?, receipt=?
                            WHERE id=?
                            """,
                            (p_date, pid, supplier, qty, bp, total, paid_from_cash, notes, receipt, pur_id),
                        )
                        if old_paid or paid_from_cash:
                            if old_date:
                                affected_purchase_dates.add(old_date)
                            affected_purchase_dates.add(p_date)
                        stats["purchases_updated"] += 1
                else:
                    c.execute(
                        """
                        INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, paid_from_cash, notes, receipt)
                        VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (p_date, pid, supplier, qty, bp, total, paid_from_cash, notes, receipt),
                    )
                    if paid_from_cash:
                        affected_purchase_dates.add(p_date)
                    stats["purchases_inserted"] += 1

        # 3. DAILY SALES
        if "Daily Sales" in sheets:
            headers, rows = sheets["Daily Sales"]
            existing_sales_by_id = {
                int(r["id"]): dict(r)
                for r in c.execute("SELECT id, sales_date, cash, COALESCE(stock_spent, 0) AS stock_spent, mpesa, total FROM daily_sales").fetchall()
            }
            existing_sales_by_date = {
                str(r["sales_date"]): int(r["id"])
                for r in existing_sales_by_id.values()
                if r["sales_date"]
            }

            for row_idx, raw_row in enumerate(rows, start=2):
                d = _row_to_dict(headers, raw_row)
                s_date = _parse_date_str(d.get("sales_date") or d.get("date"))
                if not s_date:
                    stats["warnings"].append(f"Daily Sales row {row_idx}: skipped (invalid or empty sales_date).")
                    continue
                cash = round(_to_float(d.get("cash"), 0.0), 2)
                stock_spent = round(_to_float(d.get("stock_spent"), 0.0), 2)
                mpesa = round(_to_float(d.get("mpesa"), 0.0), 2)

                # Respect cash purchases if any exist for that date
                pur_spent = float(
                    c.execute(
                        "SELECT COALESCE(SUM(total), 0) FROM purchases WHERE purchase_date=? AND paid_from_cash=1",
                        (s_date,),
                    ).fetchone()[0] or 0.0
                )
                if pur_spent > 0:
                    stock_spent = round(pur_spent, 2)
                total = round(cash + stock_spent + mpesa, 2)

                raw_id = d.get("id")
                sid = _to_int(raw_id, 0) if raw_id not in (None, "") else 0
                target_id = sid if sid in existing_sales_by_id else existing_sales_by_date.get(s_date, 0)

                if target_id:
                    cur_row = existing_sales_by_id[target_id]
                    changed = (
                        (cur_row["sales_date"] or "") != s_date
                        or round(float(cur_row["cash"] or 0.0), 2) != cash
                        or round(float(cur_row["stock_spent"] or 0.0), 2) != stock_spent
                        or round(float(cur_row["mpesa"] or 0.0), 2) != mpesa
                        or round(float(cur_row["total"] or 0.0), 2) != total
                    )
                    if changed:
                        c.execute(
                            """
                            UPDATE daily_sales
                            SET sales_date=?, cash=?, stock_spent=?, mpesa=?, total=?
                            WHERE id=?
                            """,
                            (s_date, cash, stock_spent, mpesa, total, target_id),
                        )
                        stats["sales_updated"] += 1
                else:
                    cur = c.execute(
                        """
                        INSERT INTO daily_sales(sales_date, cash, stock_spent, mpesa, total)
                        VALUES(?, ?, ?, ?, ?)
                        """,
                        (s_date, cash, stock_spent, mpesa, total),
                    )
                    new_sid = int(cur.lastrowid)
                    existing_sales_by_id[new_sid] = {
                        "id": new_sid, "sales_date": s_date, "cash": cash,
                        "stock_spent": stock_spent, "mpesa": mpesa, "total": total,
                    }
                    existing_sales_by_date[s_date] = new_sid
                    stats["sales_inserted"] += 1

        if affected_purchase_dates:
            _sync_daily_sales_stock_spent_in_conn(c, affected_purchase_dates)

        # 4. COLLECTED MONEY
        if "Collected Money" in sheets:
            headers, rows = sheets["Collected Money"]
            existing_cm_by_id = {
                int(r["id"]): dict(r)
                for r in c.execute("SELECT id, deposit_date, cash_collected, mpesa_sales, total_collected, notes FROM collected_money").fetchall()
            }
            existing_cm_by_date = {
                str(r["deposit_date"]): int(r["id"])
                for r in existing_cm_by_id.values()
                if r["deposit_date"]
            }

            for row_idx, raw_row in enumerate(rows, start=2):
                d = _row_to_dict(headers, raw_row)
                dep_date = _parse_date_str(d.get("deposit_date") or d.get("date"))
                if not dep_date:
                    stats["warnings"].append(f"Collected Money row {row_idx}: skipped (invalid or empty deposit_date).")
                    continue
                cash_col = round(_to_float(d.get("cash_collected"), 0.0), 2)
                mpesa_col = round(_to_float(d.get("mpesa_sales"), 0.0), 2)
                raw_tot = round(_to_float(d.get("total_collected"), 0.0), 2)
                tot_col = round(cash_col + mpesa_col, 2) if (cash_col > 0 or mpesa_col > 0 or raw_tot == 0) else raw_tot
                notes = str(d.get("notes") or "").strip()

                raw_id = d.get("id")
                cid = _to_int(raw_id, 0) if raw_id not in (None, "") else 0
                target_id = cid if cid in existing_cm_by_id else existing_cm_by_date.get(dep_date, 0)

                if target_id:
                    cur_row = existing_cm_by_id[target_id]
                    changed = (
                        (cur_row["deposit_date"] or "") != dep_date
                        or round(float(cur_row["cash_collected"] or 0.0), 2) != cash_col
                        or round(float(cur_row["mpesa_sales"] or 0.0), 2) != mpesa_col
                        or round(float(cur_row["total_collected"] or 0.0), 2) != tot_col
                        or (cur_row["notes"] or "") != notes
                    )
                    if changed:
                        c.execute(
                            """
                            UPDATE collected_money
                            SET deposit_date=?, cash_collected=?, mpesa_sales=?, total_collected=?, notes=?
                            WHERE id=?
                            """,
                            (dep_date, cash_col, mpesa_col, tot_col, notes, target_id),
                        )
                        stats["collected_updated"] += 1
                else:
                    cur = c.execute(
                        """
                        INSERT INTO collected_money(deposit_date, cash_collected, mpesa_sales, total_collected, notes)
                        VALUES(?, ?, ?, ?, ?)
                        """,
                        (dep_date, cash_col, mpesa_col, tot_col, notes),
                    )
                    new_cid = int(cur.lastrowid)
                    existing_cm_by_id[new_cid] = {
                        "id": new_cid, "deposit_date": dep_date, "cash_collected": cash_col,
                        "mpesa_sales": mpesa_col, "total_collected": tot_col, "notes": notes,
                    }
                    existing_cm_by_date[dep_date] = new_cid
                    stats["collected_inserted"] += 1

        c.commit()
    except Exception as e:
        c.rollback()
        c.close()
        return False, {"error": f"Import failed (no changes applied): {e}"}

    c.close()

    stats["total_changes"] = (
        stats["products_inserted"]
        + stats["products_updated"]
        + stats["purchases_inserted"]
        + stats["purchases_updated"]
        + stats["sales_inserted"]
        + stats["sales_updated"]
        + stats["collected_inserted"]
        + stats["collected_updated"]
    )

    # Record current Excel hash so watcher does not re-trigger on the same file
    try:
        sha = _sha256_file(xlsx_path)
        stat = xlsx_path.stat()
        save_sync_state(db_path, {
            "xlsx_sha256": sha,
            "xlsx_mtime": stat.st_mtime,
            "last_imported_at": datetime.now().isoformat(timespec="seconds"),
        })
    except Exception:
        pass

    return True, stats


def has_excel_external_changes(db_path: Path, xlsx_path: Path | None = None) -> bool:
    """Returns True if data/neema_shop.xlsx exists and differs from last synced SHA-256."""
    db_path = Path(db_path)
    xlsx_path = Path(xlsx_path) if xlsx_path else default_excel_path(db_path)
    if not xlsx_path.exists():
        return False
    state = load_sync_state(db_path)
    last_sha = state.get("xlsx_sha256")
    if not last_sha:
        return False
    try:
        return _sha256_file(xlsx_path) != last_sha
    except Exception:
        return False
