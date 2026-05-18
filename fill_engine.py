#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Reusable form-filling engine.

Usage:
    python fill_engine.py dicts/1.json word_document/1.docx results/1_filled.docx

The engine:
    1. Unpacks the .docx
    2. Loads the dictionary (JSON)
    3. Walks every row, every cell:
       - cell has text → remember as label
       - cell is empty   → look up label in dict, fill
    4. Packs back to .docx

Only the JSON dict changes per form. The engine stays the same.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from lxml import etree

# ── Paths ──────────────────────────────────────────

SKILL_DIR = os.path.expanduser(
    r'~\.claude\plugins\cache\anthropic-agent-skills\document-skills\2c7ec5e78b8e\skills\docx')
UNPACK_SCRIPT = os.path.join(SKILL_DIR, 'scripts', 'office', 'unpack.py')
PACK_SCRIPT   = os.path.join(SKILL_DIR, 'scripts', 'office', 'pack.py')

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

def qn(tag):
    return '{%s}%s' % (W, tag)

# ── XML helpers ────────────────────────────────────

def cell_text(cell):
    parts = []
    for t in cell.iter(qn('t')):
        if t.text:
            parts.append(t.text)
    return ''.join(parts).strip()

def cell_is_empty(cell):
    return cell_text(cell) == ''

def fill_cell(cell, text):
    """Put text into a cell, preserving its existing paragraph structure."""
    for p in cell.findall(qn('p')):
        # Find the target paragraph — one that's empty
        para_text = ''
        for t in p.iter(qn('t')):
            if t.text:
                para_text += t.text
        if para_text.strip():
            continue

        # Clear existing runs
        for r in list(p.findall(qn('r'))):
            p.remove(r)

        # Remove bookmarks
        for child in list(p):
            if 'bookmark' in child.tag:
                p.remove(child)

        # Create new run (font inherits from defaults)
        r = etree.SubElement(p, qn('r'))
        rpr = etree.SubElement(r, qn('rPr'))
        etree.SubElement(rpr, qn('rFonts'), {qn('hint'): 'eastAsia'})
        t = etree.SubElement(r, qn('t'))
        t.text = text
        return True
    return False

# ── Core logic ─────────────────────────────────────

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
                return cell
    return None

def match_header_table(collected_headers, header_tables):
    """Find a header_table entry whose headers match the collected ones."""
    for ht in header_tables:
        if ht['headers'] == collected_headers:
            return ht
    return None

def fill(document_xml, config):
    """Walk all tables. Use same rules as scan_labels to detect labels,
    then fill from config."""
    # Support both new format {"normal":..., "header_tables":...} and old flat dict
    if isinstance(config, dict) and 'normal' in config:
        normal_dict = config.get('normal', {})
        header_tables = config.get('header_tables', [])
    else:
        normal_dict = config
        header_tables = []

    parser = etree.XMLParser(remove_blank_text=False)
    tree = etree.parse(document_xml, parser)
    root = tree.getroot()

    tables = root.findall('.//' + qn('tbl'))
    if not tables:
        print('ERROR: No tables found in document.')
        return 0

    filled = 0

    for tbl in tables:
        rows = tbl.findall(qn('tr'))
        header_data = None   # matched header_table entry
        header_cols = []     # column indices of header cells
        data_row_idx = 0     # which data row we're on

        for row_idx, row in enumerate(rows):
            cells = row.findall(qn('tc'))
            row_header_names = []
            row_header_cols = []

            for col_idx in range(len(cells)):
                txt = cell_text(cells[col_idx])
                if not txt:
                    continue

                # --- Rule 1: right neighbor empty → normal label ---
                if col_idx + 1 < len(cells) and cell_is_empty(cells[col_idx + 1]):
                    if txt in normal_dict:
                        fill_cell(cells[col_idx + 1], normal_dict[txt])
                        print(f'  {txt} → {normal_dict[txt]}')
                        filled += 1
                    continue

                # --- Rule 2: enter header detection ---
                enter_header = False
                if col_idx + 1 < len(cells) and not cell_is_empty(cells[col_idx + 1]):
                    enter_header = True
                elif col_idx + 1 >= len(cells):
                    enter_header = True

                if enter_header:
                    below = get_independent_cell_below(tbl, row_idx, col_idx)
                    if below is not None and cell_is_empty(below):
                        row_header_names.append(txt)
                        row_header_cols.append(col_idx)
                    continue

            # If we collected headers in this row, try to match and fill data rows
            if row_header_names:
                ht = match_header_table(row_header_names, header_tables)
                if ht:
                    header_data = ht
                    header_cols = row_header_cols
                    data_row_idx = 0
                continue

            # If we have active headers and this row is a data row, fill it
            if header_data and data_row_idx < len(header_data['data']):
                data_row = header_data['data'][data_row_idx]
                all_empty_headers = all(
                    col_idx < len(cells) and cell_is_empty(cells[col_idx])
                    for col_idx in header_cols
                    if not is_vmerge_continue(cells[col_idx] if col_idx < len(cells) else None)
                )
                # Fill each header column
                for hi, col_idx in enumerate(header_cols):
                    if col_idx < len(cells) and hi < len(data_row):
                        if cell_is_empty(cells[col_idx]) and not is_vmerge_continue(cells[col_idx]):
                            fill_cell(cells[col_idx], data_row[hi])
                            print(f'  {header_data["headers"][hi]}[{data_row_idx}] → {data_row[hi]}')
                            filled += 1
                data_row_idx += 1

    tree.write(document_xml, encoding='UTF-8', xml_declaration=True)
    return filled

# ── Main ──────────────────────────────────────────

def main():
    if len(sys.argv) != 4:
        print('Usage: python fill_engine.py <dict.json> <input.docx> <output.docx>')
        print('Example: python fill_engine.py dicts/1.json word_document/1.docx results/1_filled.docx')
        sys.exit(1)

    dict_path   = sys.argv[1]
    input_docx  = sys.argv[2]
    output_docx = sys.argv[3]

    # Load dictionary
    with open(dict_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    normals = config.get('normal', {}) if isinstance(config, dict) else {}
    headers = config.get('header_tables', []) if isinstance(config, dict) else []
    print(f'Loaded dict: {len(normals)} normal + {len(headers)} header tables')

    # Create temp directory for unpacking
    tmpdir = tempfile.mkdtemp(prefix='fill_')

    try:
        # Step 1: Unpack
        print(f'Unpacking {input_docx} ...')
        subprocess.run([sys.executable, UNPACK_SCRIPT, input_docx, tmpdir],
                       capture_output=True, check=True)

        document_xml = os.path.join(tmpdir, 'word', 'document.xml')
        if not os.path.exists(document_xml):
            print(f'ERROR: document.xml not found in unpacked content.')
            sys.exit(1)

        # Step 2: Fill
        print('Filling ...')
        filled = fill(document_xml, config)

        # Step 3: Pack
        print(f'Packing to {output_docx} ...')
        os.makedirs(os.path.dirname(os.path.abspath(output_docx)), exist_ok=True)
        subprocess.run([sys.executable, PACK_SCRIPT, tmpdir, output_docx,
                        '--original', input_docx, '--validate', 'false'],
                       capture_output=True, check=True)

        print(f'Done. Filled {filled} cells. Output: {output_docx}')

    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

if __name__ == '__main__':
    main()
