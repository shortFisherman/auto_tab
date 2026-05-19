"""Table structure scanner. Analyzes .docx to extract normal and header labels."""
from __future__ import annotations

from lxml import etree

from src._xml_utils import cell_is_empty, cell_text, is_vmerge_continue, qn


def get_independent_cell_below(tbl: etree._Element, row_idx: int, col_idx: int) -> tuple[etree._Element | None, int]:
    rows = tbl.findall(qn('tr'))
    for r in range(row_idx + 1, len(rows)):
        cells = rows[r].findall(qn('tc'))
        if col_idx < len(cells):
            cell = cells[col_idx]
            if not is_vmerge_continue(cell):
                return cell, r
    return None, -1


def count_empty_below(tbl: etree._Element, row_idx: int, col_idx: int) -> int:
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


def count_data_rows_below(tbl: etree._Element, header_row_idx: int, header_cols: list[int]) -> int:
    counts = [count_empty_below(tbl, header_row_idx, ci) for ci in header_cols]
    return min(counts) if counts else 0


def scan(document_xml: str) -> tuple[dict[str, str], list[dict]]:
    parser = etree.XMLParser(remove_blank_text=False)
    tree = etree.parse(document_xml, parser)
    root = tree.getroot()

    tables = root.findall('.//' + qn('tbl'))
    normals: dict[str, str] = {}
    header_tables: list[dict] = []
    claimed: set[tuple[int, int]] = set()

    for tbl in tables:
        rows = tbl.findall(qn('tr'))
        for row_idx, row in enumerate(rows):
            cells = row.findall(qn('tc'))
            current_header_cols: list[int] = []
            current_header_names: list[str] = []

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
                                for hc in current_header_cols:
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
                    for hc in current_header_cols:
                        claimed.add((row_idx + 1 + dr, hc))
                header_tables.append({
                    "headers": list(current_header_names),
                    "data": [[""] * len(current_header_names) for _ in range(n_rows)]
                })

    return normals, header_tables
