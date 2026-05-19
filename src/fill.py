"""Dict-driven form filling. Does not analyze table structure — just looks up cell text in the dict."""
from lxml import etree

from src._xml_utils import cell_is_empty, cell_text, is_vmerge_continue, qn


def fill_cell(cell: etree._Element, text: str) -> bool:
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

# ── Core ──────────────────────────────────────────

def fill(document_xml: str, config: dict, quiet: bool = False) -> int:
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
                    if col_idx + 1 < len(cells) and cell_is_empty(cells[col_idx + 1]):
                        if fill_cell(cells[col_idx + 1], normal_dict[txt]):
                            if not quiet:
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
                                    if fill_cell(target, data_row[hi]):
                                        if not quiet:
                                            print(f'  {ht["headers"][hi]}[{dr_idx}] → {data_row[hi]}')
                                        filled += 1
                    skip = n_cols - 1
                    continue

    tree.write(document_xml, encoding='UTF-8', xml_declaration=True)
    return filled
