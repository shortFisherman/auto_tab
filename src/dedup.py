"""
Label deduplication — handles duplicate label names.

    dedup:  rename duplicates in-place (名称 → 名称_2, 名称_3, ...)
    undo:   revert the renames after filling

Usage:
    python -m src dedup documents/8.docx                      → creates 8_fixed.docx + dicts/8_renames.json
    python -m src dedup --undo results/8_filled.docx dicts/8_renames.json
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from lxml import etree

_OFFICE_DIR = os.path.join(os.path.dirname(__file__), '_office')
UNPACK_SCRIPT = os.path.join(_OFFICE_DIR, 'unpack.py')
PACK_SCRIPT   = os.path.join(_OFFICE_DIR, 'pack.py')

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

def rename_cell(cell, new_text):
    for t in cell.iter(qn('t')):
        if t.text:
            t.text = new_text
            return

def dedup(document_xml, renames_path):
    """Collect all cell texts, rename duplicates with _2, _3 suffixes, save mapping."""
    parser = etree.XMLParser(remove_blank_text=False)
    tree = etree.parse(document_xml, parser)
    root = tree.getroot()

    tables = root.findall('.//' + qn('tbl'))

    # First pass: collect all cell texts
    all_texts = []
    for tbl in tables:
        for row in tbl.findall(qn('tr')):
            for cell in row.findall(qn('tc')):
                txt = cell_text(cell)
                if txt:
                    all_texts.append(txt)

    # Find texts that appear more than once
    counts = {}
    for txt in all_texts:
        counts[txt] = counts.get(txt, 0) + 1
    duplicates = {txt for txt, c in counts.items() if c > 1}

    if not duplicates:
        if renames_path:
            os.makedirs(os.path.dirname(os.path.abspath(renames_path)), exist_ok=True)
            with open(renames_path, 'w', encoding='utf-8') as f:
                json.dump({}, f, ensure_ascii=False, indent=4)
        print('No duplicates found.')
        return 0

    # Second pass: rename duplicate occurrences in-place
    renames = {}
    counters = {txt: 0 for txt in duplicates}

    for tbl in tables:
        for row in tbl.findall(qn('tr')):
            for cell in row.findall(qn('tc')):
                txt = cell_text(cell)
                if txt in duplicates:
                    counters[txt] += 1
                    if counters[txt] > 1:
                        new_name = f"{txt}_{counters[txt]}"
                        rename_cell(cell, new_name)
                        renames[new_name] = txt
                        print(f'  {txt} → {new_name}')

    tree.write(document_xml, encoding='UTF-8', xml_declaration=True)

    if renames and renames_path:
        os.makedirs(os.path.dirname(os.path.abspath(renames_path)), exist_ok=True)
        with open(renames_path, 'w', encoding='utf-8') as f:
            json.dump(renames, f, ensure_ascii=False, indent=4)
        print(f'Renames saved to {renames_path}')

    return len(renames)

def undo(document_xml, renames):
    """Revert label renames: 名称_2 → 名称.
    `renames` can be a file path (str) or a dict."""
    if isinstance(renames, str):
        with open(renames, 'r', encoding='utf-8') as f:
            renames = json.load(f)

    parser = etree.XMLParser(remove_blank_text=False)
    tree = etree.parse(document_xml, parser)
    root = tree.getroot()

    count = 0
    for t in root.iter(qn('t')):
        if t.text and t.text in renames:
            t.text = renames[t.text]
            print(f'  {t.text} ← (reverted)')
            count += 1

    if count:
        tree.write(document_xml, encoding='UTF-8', xml_declaration=True)

    return count

# ── CLI ──────────────────────────────────────────

def run_dedup(input_docx):
    renames_path = input_docx.replace('.docx', '_renames.json').replace('documents/', 'dicts/')

    tmpdir = tempfile.mkdtemp(prefix='dedup_')
    try:
        subprocess.run([sys.executable, UNPACK_SCRIPT, input_docx, tmpdir],
                       capture_output=True, check=True)

        document_xml = os.path.join(tmpdir, 'word', 'document.xml')
        count = dedup(document_xml, renames_path)

        if count > 0:
            subprocess.run([sys.executable, PACK_SCRIPT, tmpdir, input_docx,
                            '--original', input_docx, '--validate', 'false'],
                           capture_output=True, check=True)
            print(f'Dedup applied to {input_docx}')
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

def run_undo(input_docx, renames_path):
    tmpdir = tempfile.mkdtemp(prefix='undedup_')
    try:
        subprocess.run([sys.executable, UNPACK_SCRIPT, input_docx, tmpdir],
                       capture_output=True, check=True)

        document_xml = os.path.join(tmpdir, 'word', 'document.xml')
        count = undo(document_xml, renames_path)

        if count > 0:
            subprocess.run([sys.executable, PACK_SCRIPT, tmpdir, input_docx,
                            '--original', input_docx, '--validate', 'false'],
                           capture_output=True, check=True)
            print(f'Reverted {count} labels in {input_docx}')
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

def main():
    if len(sys.argv) < 2:
        print('Usage:')
        print('  python -m src dedup <input.docx>')
        print('  python -m src dedup --undo <filled.docx> <renames.json>')
        sys.exit(1)

    if sys.argv[1] == '--undo':
        if len(sys.argv) != 4:
            print('Usage: python -m src dedup --undo <filled.docx> <renames.json>')
            sys.exit(1)
        run_undo(sys.argv[2], sys.argv[3])
    else:
        run_dedup(sys.argv[1])

if __name__ == '__main__':
    main()
