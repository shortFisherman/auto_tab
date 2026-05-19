"""
Pipeline orchestration: one unpack, one pack total.

    prepare → unpack → dedup → scan (keeps cached state)
    run     → fill → undo → pack (cleans up cached state)
"""

import json
import os
import shutil
import subprocess
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE_DIR = os.path.join(_PROJECT_ROOT, '.cache')

_OFFICE_DIR = os.path.join(os.path.dirname(__file__), '_office')
UNPACK_SCRIPT = os.path.join(_OFFICE_DIR, 'unpack.py')
PACK_SCRIPT   = os.path.join(_OFFICE_DIR, 'pack.py')


def _run(*args: str) -> None:
    r = subprocess.run(args, capture_output=True, text=True)
    if r.stderr:
        print(r.stderr, file=sys.stderr, end='')
    r.check_returncode()


def _cache_path(docx_path: str) -> str:
    basename = os.path.splitext(os.path.basename(docx_path))[0]
    return os.path.join(_CACHE_DIR, basename)


def _renames_path(docx_path: str) -> str:
    basename = os.path.splitext(os.path.basename(docx_path))[0]
    return os.path.join('dicts', basename + '_renames.json')


def do_prepare(input_docx: str, output_json: str | None = None, quiet: bool = False) -> None:
    """Unpack → dedup → scan. Cached state persists for do_run."""
    cache = _cache_path(input_docx)
    if os.path.exists(cache):
        shutil.rmtree(cache)

    _run(sys.executable, UNPACK_SCRIPT, input_docx, cache)
    document_xml = os.path.join(cache, 'word', 'document.xml')

    # Dedup → modified document.xml in cache
    from src.dedup import dedup
    rp = _renames_path(input_docx)
    dedup(document_xml, rp, quiet=quiet)

    # Scan → dict template
    from src.scanner import scan
    normals, header_tables = scan(document_xml)

    if output_json:
        result = {"normal": normals, "header_tables": header_tables}
        os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=4)
        print(f'Template → {output_json}')


def do_run(dict_path: str, input_docx: str, output_docx: str, quiet: bool = False) -> None:
    """Fill → undo → pack. Reads from cached state, cleans up after."""
    with open(dict_path, 'r', encoding='utf-8') as f:
        config: dict = json.load(f)

    rp = _renames_path(input_docx)
    renames: dict = {}
    if os.path.exists(rp):
        with open(rp, 'r', encoding='utf-8') as f:
            renames = json.load(f)

    cache = _cache_path(input_docx)
    if not os.path.exists(cache):
        raise FileNotFoundError(
            f'Prepared state not found at {cache}. '
            f'Run "python -m src prepare {input_docx}" first.'
        )

    document_xml = os.path.join(cache, 'word', 'document.xml')

    # Fill
    from src.fill import fill
    normals = config.get('normal', {}) if isinstance(config, dict) else {}
    headers = config.get('header_tables', []) if isinstance(config, dict) else []
    print(f'Loaded dict: {len(normals)} normal + {len(headers)} header tables')
    print('Filling ...')
    filled = fill(document_xml, config, quiet=quiet)

    # Undo
    from src.dedup import undo
    undo(document_xml, renames, quiet=quiet)

    # Pack result. Original stays untouched.
    os.makedirs(os.path.dirname(os.path.abspath(output_docx)), exist_ok=True)
    _run(sys.executable, PACK_SCRIPT, cache, output_docx,
         '--original', input_docx, '--validate', 'false')
    print(f'Done. Filled {filled} cells → {output_docx}')

    # Clean up
    shutil.rmtree(cache, ignore_errors=True)
