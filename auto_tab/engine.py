"""Dict-driven form filling. Does not analyze table structure — just looks up cell text in the dict."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from lxml import etree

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
    for p in cell.findall(qn('p')):
        para_text = ''
        for t in p.iter(qn('t')):
            if t.text:
                para_text += t.text
        if para_text.strip():
            continue
        for r in list(p.findall(qn('r'))):
            p.remove(r)
        for child in list(p):
            if 'bookmark' in child.tag:
                p.remove(child)
        r = etree.SubElement(p, qn('r'))
        rpr = etree.SubElement(r, qn('rPr'))
        etree.SubElement(rpr, qn('rFonts'), {qn('hint'): 'eastAsia'})
        t = etree.SubElement(r, qn('t'))
        t.text = text
        return True
    return False

def is_vmerge_continue(cell):
    tcpr = cell.find(qn('tcPr'))
    if tcpr is None:
        return False
    vm = tcpr.find(qn('vMerge'))
    if vm is None:
        return False
    val = vm.get(qn('val'), None)
    return val is None or val == 'continue'

# ── Core ──────────────────────────────────────────

def fill(document_xml, config):
    if isinstance(config, dict) and 'normal' in config:
        normal_dict = config.get('normal', {})
        header_tables = config.get('header_tables', [])
    else:
        normal_dict = config
        header_tables = []

    header_index = {ht['headers'][0]: ht for ht in header_tables if ht['headers']}

    parser = etree.XMLParser(remove_blank_text=False)
    tree = etree.parse(document_xml, parser)
    root = tree.getroot()

    tables = root.findall('.//' + qn('tbl'))
    if not tables:
        return 0

    filled = 0

    for tbl in tables:
        rows = tbl.findall(qn('tr'))

        for row_idx, row in enumerate(rows):
            cells = row.findall(qn('tc'))
            skip = 0

            for col_idx in range(len(cells)):
                if skip > 0:
                    skip -= 1
                    continue

                txt = cell_text(cells[col_idx])
                if not txt:
                    continue

                if txt in normal_dict:
                    if col_idx + 1 < len(cells):
                        fill_cell(cells[col_idx + 1], normal_dict[txt])
                        print(f'  {txt} → {normal_dict[txt]}')
                        filled += 1
                        skip = 1
                    continue

                ht = header_index.get(txt)
                if ht:
                    n_cols = len(ht['headers'])
                    col_start = col_idx
                    for dr_idx, data_row in enumerate(ht['data']):
                        target_row_idx = row_idx + 1 + dr_idx
                        if target_row_idx >= len(rows):
                            break
                        target_cells = rows[target_row_idx].findall(qn('tc'))
                        for hi in range(n_cols):
                            tc = col_start + hi
                            if tc < len(target_cells) and hi < len(data_row):
                                target = target_cells[tc]
                                if cell_is_empty(target) and not is_vmerge_continue(target):
                                    fill_cell(target, data_row[hi])
                                    print(f'  {ht["headers"][hi]}[{dr_idx}] → {data_row[hi]}')
                                    filled += 1
                    skip = n_cols - 1
                    continue

    tree.write(document_xml, encoding='UTF-8', xml_declaration=True)
    return filled

def run(dict_path, input_docx, output_docx):
    with open(dict_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    normals = config.get('normal', {}) if isinstance(config, dict) else {}
    headers = config.get('header_tables', []) if isinstance(config, dict) else []
    print(f'Loaded dict: {len(normals)} normal + {len(headers)} header tables')

    tmpdir = tempfile.mkdtemp(prefix='fill_')
    try:
        print(f'Unpacking {input_docx} ...')
        subprocess.run([sys.executable, UNPACK_SCRIPT, input_docx, tmpdir],
                       capture_output=True, check=True)

        document_xml = os.path.join(tmpdir, 'word', 'document.xml')
        if not os.path.exists(document_xml):
            raise FileNotFoundError('document.xml not found in unpacked content')

        print('Filling ...')
        filled = fill(document_xml, config)

        print(f'Packing to {output_docx} ...')
        os.makedirs(os.path.dirname(os.path.abspath(output_docx)), exist_ok=True)
        subprocess.run([sys.executable, PACK_SCRIPT, tmpdir, output_docx,
                        '--original', input_docx, '--validate', 'false'],
                       capture_output=True, check=True)

        print(f'Done. Filled {filled} cells. Output: {output_docx}')
        return filled
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
