"""
Pipeline orchestration: unpack once, run multiple modules, pack once.

    prepare  →  dedup + scan in one unpack
    run      →  dedup + fill + undo in one unpack
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

_OFFICE_DIR = os.path.join(os.path.dirname(__file__), '_office')
UNPACK_SCRIPT = os.path.join(_OFFICE_DIR, 'unpack.py')
PACK_SCRIPT   = os.path.join(_OFFICE_DIR, 'pack.py')

def _renames_path(docx_path):
    return docx_path.replace('.docx', '_renames.json').replace('documents/', 'dicts/')


def do_prepare(input_docx, output_json=None):
    """Unpack → dedup → scan → pack. Saves renames and dict template."""
    tmpdir = tempfile.mkdtemp(prefix='prepare_')
    try:
        subprocess.run([sys.executable, UNPACK_SCRIPT, input_docx, tmpdir],
                       capture_output=True, check=True)
        document_xml = os.path.join(tmpdir, 'word', 'document.xml')

        # Dedup
        from src.dedup import dedup
        rp = _renames_path(input_docx)
        dedup(document_xml, rp)

        # Scan
        from src.scanner import scan
        normals, header_tables = scan(document_xml)

        # Output dict
        if output_json:
            result = {"normal": normals, "header_tables": header_tables}
            os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
            with open(output_json, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=4)
            print(f'Template → {output_json}')
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def do_run(dict_path, input_docx, output_docx):
    """Unpack → dedup → fill → undo → pack."""
    with open(dict_path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    rp = _renames_path(input_docx)
    renames = {}
    if os.path.exists(rp):
        with open(rp, 'r', encoding='utf-8') as f:
            renames = json.load(f)

    tmpdir = tempfile.mkdtemp(prefix='run_')
    try:
        subprocess.run([sys.executable, UNPACK_SCRIPT, input_docx, tmpdir],
                       capture_output=True, check=True)
        document_xml = os.path.join(tmpdir, 'word', 'document.xml')

        # Dedup
        from src.dedup import dedup
        dedup(document_xml, None)

        # Fill
        from src.engine import fill
        normals = config.get('normal', {}) if isinstance(config, dict) else {}
        headers = config.get('header_tables', []) if isinstance(config, dict) else []
        print(f'Loaded dict: {len(normals)} normal + {len(headers)} header tables')
        print('Filling ...')
        filled = fill(document_xml, config)

        # Undo
        from src.dedup import undo
        undo(document_xml, renames)

        # Pack result only. Original stays untouched.
        os.makedirs(os.path.dirname(os.path.abspath(output_docx)), exist_ok=True)
        subprocess.run([sys.executable, PACK_SCRIPT, tmpdir, output_docx,
                        '--original', input_docx, '--validate', 'false'],
                       capture_output=True, check=True)
        print(f'Done. Filled {filled} cells → {output_docx}')

    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
