"""Shared XML utilities for Word document processing."""
from lxml import etree

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def qn(tag: str) -> str:
    return '{%s}%s' % (W, tag)


def cell_text(cell: etree._Element) -> str:
    parts = []
    for t in cell.iter(qn('t')):
        if t.text:
            parts.append(t.text)
    return ''.join(parts).strip()


def cell_is_empty(cell: etree._Element) -> bool:
    return cell_text(cell) == ''


def is_vmerge_continue(cell: etree._Element) -> bool:
    tcpr = cell.find(qn('tcPr'))
    if tcpr is None:
        return False
    vm = tcpr.find(qn('vMerge'))
    if vm is None:
        return False
    return vm.get(qn('val')) == 'continue'
