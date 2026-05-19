"""Label deduplication — handles duplicate label names.

    dedup:  rename duplicates in-place (名称 → 名称_2, 名称_3, ...)
    undo:   revert the renames after filling
"""

import json
import os
from lxml import etree

from src._xml_utils import cell_text, qn


def rename_cell(cell: etree._Element, new_text: str) -> None:
    replaced = False
    for t in cell.iter(qn('t')):
        if t.text:
            if not replaced:
                t.text = new_text
                replaced = True
            else:
                t.text = ''


def dedup(document_xml: str, renames_path: str | None, quiet: bool = False) -> int:
    """Collect all cell texts, rename duplicates with _2, _3 suffixes, save mapping."""
    parser = etree.XMLParser(remove_blank_text=False)
    tree = etree.parse(document_xml, parser)
    root = tree.getroot()

    tables = root.findall('.//' + qn('tbl'))

    # First pass: collect all cell texts
    all_texts: list[str] = []
    for tbl in tables:
        for row in tbl.findall(qn('tr')):
            for cell in row.findall(qn('tc')):
                txt = cell_text(cell)
                if txt:
                    all_texts.append(txt)

    # Find texts that appear more than once
    counts: dict[str, int] = {}
    for txt in all_texts:
        counts[txt] = counts.get(txt, 0) + 1
    duplicates = {txt for txt, c in counts.items() if c > 1}

    if not duplicates:
        print('No duplicates found.')
        return 0

    # Second pass: rename duplicate occurrences in-place
    renames: dict[str, str] = {}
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
                        if not quiet:
                            print(f'  {txt} → {new_name}')

    tree.write(document_xml, encoding='UTF-8', xml_declaration=True)

    if renames and renames_path:
        os.makedirs(os.path.dirname(os.path.abspath(renames_path)), exist_ok=True)
        with open(renames_path, 'w', encoding='utf-8') as f:
            json.dump(renames, f, ensure_ascii=False, indent=4)
        print(f'Renames saved to {renames_path}')

    return len(renames)


def undo(document_xml: str, renames: str | dict, quiet: bool = False) -> int:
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
            if not quiet:
                print(f'  {t.text} ← (reverted)')
            count += 1

    if count:
        tree.write(document_xml, encoding='UTF-8', xml_declaration=True)

    return count
