"""Table structure scanner. Analyzes .docx to extract normal and header labels."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from lxml import etree

_OFFICE_DIR = os.path.join(os.path.dirname(__file__), '_office')
UNPACK_SCRIPT = os.path.join(_OFFICE_DIR, 'unpack.py')

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

def qn(tag):
    return '{%s}%s' % (W, tag)

def cell_text(cell):
    parts = []
    for t in cell.iter(qn('t')):
        if t.text:
            parts.append(t.text)
    return ''.join(parts).strip()

def cell_is_empty(cell):
    return cell_text(cell) == ''

def is_vmerge_continue(cell):
    tcpr = cell.find(qn('tcPr'))
    if tcpr is None:
        return False
    vm = tcpr.find(qn('vMerge'))
    if vm is None:
        return False
    val = vm.get(qn('val'), None)
    return val is None or val == 'continue'

def get_independent_cell_below(tbl, row_idx, col_idx):
    rows = tbl.findall(qn('tr'))
    for r in range(row_idx + 1, len(rows)):
        cells = rows[r].findall(qn('tc'))
        if col_idx < len(cells):
            cell = cells[col_idx]
            if not is_vmerge_continue(cell):
                return cell, r
    return None, -1

def count_empty_below(tbl, row_idx, col_idx):
    rows = tbl.findall(qn('tr'))
    count = 0
    for r in range(row_idx + 1, len(rows)):
        cells = rows[r].findall(qn('tc'))
        if col_idx >= len(cells):
            break
        cell = cells[col_idx]
        if is_vmerge_continue(cell):
            continue
        if cell_is_empty(cell):
            count += 1
        else:
            break
    return count

def count_data_rows_below(tbl, header_row_idx, header_cols):
    counts = [count_empty_below(tbl, header_row_idx, ci) for ci in header_cols]
    return min(counts) if counts else 0

def scan(document_xml):
    parser = etree.XMLParser(remove_blank_text=False)
    tree = etree.parse(document_xml, parser)
    root = tree.getroot()

    tables = root.findall('.//' + qn('tbl'))
    normals = {}
    header_tables = []
    claimed = set()  # (row, col) cells already owned by header tables

    for tbl_idx, tbl in enumerate(tables):
        rows = tbl.findall(qn('tr'))
        for row_idx, row in enumerate(rows):
            cells = row.findall(qn('tc'))
            current_header_cols = []
            current_header_names = []

            for col_idx in range(len(cells)):
                txt = cell_text(cells[col_idx])
                if not txt:
                    continue

                # Rule 1: right neighbor empty → normal label
                if col_idx + 1 < len(cells) and cell_is_empty(cells[col_idx + 1]):
                    if (row_idx, col_idx + 1) not in claimed and txt not in normals:
                        normals[txt] = ""
                    current_header_cols = []
                    current_header_names = []
                    continue

                # Rule 2: right neighbor has text OR no right neighbor → header detection
                enter_header = False
                if col_idx + 1 < len(cells) and not cell_is_empty(cells[col_idx + 1]):
                    enter_header = True
                elif col_idx + 1 >= len(cells):
                    enter_header = True

                if enter_header:
                    below, _ = get_independent_cell_below(tbl, row_idx, col_idx)
                    if below is not None and cell_is_empty(below):
                        current_header_cols.append(col_idx)
                        current_header_names.append(txt)
                    else:
                        # Not a header — save previous group and reset
                        if current_header_names:
                            n_rows = count_data_rows_below(tbl, row_idx, current_header_cols)
                            for dr in range(n_rows):
                                for hi, hc in enumerate(current_header_cols):
                                    claimed.add((row_idx + 1 + dr, hc))
                            header_tables.append({
                                "headers": list(current_header_names),
                                "data": [[""] * len(current_header_names) for _ in range(n_rows)]
                            })
                            current_header_cols = []
                            current_header_names = []
                    continue

            # End of row — save remaining header group
            if current_header_names:
                n_rows = count_data_rows_below(tbl, row_idx, current_header_cols)
                for dr in range(n_rows):
                    for hi, hc in enumerate(current_header_cols):
                        claimed.add((row_idx + 1 + dr, hc))
                header_tables.append({
                    "headers": list(current_header_names),
                    "data": [[""] * len(current_header_names) for _ in range(n_rows)]
                })

    return normals, header_tables

def run(input_docx, output_json=None):
    tmpdir = tempfile.mkdtemp(prefix='scan_')
    try:
        subprocess.run([sys.executable, UNPACK_SCRIPT, input_docx, tmpdir],
                       capture_output=True, check=True)

        document_xml = os.path.join(tmpdir, 'word', 'document.xml')
        if not os.path.exists(document_xml):
            raise FileNotFoundError('document.xml not found')

        normals, header_tables = scan(document_xml)

        print(f"Normal labels ({len(normals)}):")
        for k in normals:
            print(f"  {k}")

        print(f"\nHeader tables ({len(header_tables)}):")
        for i, ht in enumerate(header_tables):
            print(f"  [{i}] headers={ht['headers']}  data_rows={len(ht['data'])}")

        if output_json:
            os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
            result = {"normal": normals, "header_tables": header_tables}
            with open(output_json, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=4)
            print(f"\nTemplate written to {output_json}")

        return normals, header_tables
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
