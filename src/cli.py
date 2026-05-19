"""Command-line interface for auto_tab."""
import argparse
import json
import os
import sys

from dotenv import load_dotenv

from src.pipeline import do_prepare, do_run
from src.ai_fill_template import ai_fill_template


def _template_path(docx_path: str) -> str:
    basename = os.path.splitext(os.path.basename(docx_path))[0]
    return os.path.join('dicts', basename + '.json')


def _do_auto(
    input_docx: str,
    info_md: str,
    output_docx: str,
    *,
    model: str = "deepseek-chat",
    quiet: bool = False,
) -> None:
    """Prepare -> AI fill template -> Run, end to end."""
    load_dotenv()

    api_key = os.environ.get('DEEPSEEK_API_KEY', '')
    if not api_key:
        print('Error: DEEPSEEK_API_KEY environment variable is not set.', file=sys.stderr)
        print('Set it via: set DEEPSEEK_API_KEY=your-key  (Windows)', file=sys.stderr)
        print('         or: export DEEPSEEK_API_KEY=your-key  (Linux/Mac)', file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(info_md):
        print(f'Error: Info document not found: {info_md}', file=sys.stderr)
        sys.exit(1)

    template_path = _template_path(input_docx)

    print(f'Step 1/3: Preparing template -> {template_path}')
    do_prepare(input_docx, template_path, quiet=quiet)

    print(f'Step 2/3: AI filling template from {info_md} ...')
    filled = ai_fill_template(template_path, info_md, api_key=api_key, model=model)

    with open(template_path, 'w', encoding='utf-8') as f:
        json.dump(filled, f, ensure_ascii=False, indent=4)
    print(f'  Template filled ({len(filled.get("normal", {}))} normal + '
          f'{len(filled.get("header_tables", []))} header tables)')

    print(f'Step 3/3: Running fill -> {output_docx}')
    do_run(template_path, input_docx, output_docx, quiet=quiet)


def main() -> None:
    parser = argparse.ArgumentParser(prog='python -m src')
    sub = parser.add_subparsers(dest='command', required=True)

    prep = sub.add_parser('prepare', help='Unpack, dedup, scan -- generate dict template')
    prep.add_argument('input_docx', help='Path to input .docx file')
    prep.add_argument('--output', '-o', help='Path for output JSON template')
    prep.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    run = sub.add_parser('run', help='Fill, undo, pack -- produce filled .docx')
    run.add_argument('dict_path', help='Path to filled JSON dict')
    run.add_argument('input_docx', help='Path to input .docx file')
    run.add_argument('output_docx', help='Path for output .docx file')
    run.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    auto = sub.add_parser('auto', help='End-to-end: prepare + AI fill + run')
    auto.add_argument('input_docx', help='Path to template .docx file')
    auto.add_argument('info_md', help='Path to Markdown info document')
    auto.add_argument('--output', '-o', required=True, help='Path for output .docx file')
    auto.add_argument('--model', default='deepseek-chat', help='DeepSeek model name')
    auto.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    args = parser.parse_args()

    if args.command == 'prepare':
        do_prepare(args.input_docx, args.output, quiet=args.quiet)
    elif args.command == 'run':
        do_run(args.dict_path, args.input_docx, args.output_docx, quiet=args.quiet)
    elif args.command == 'auto':
        _do_auto(
            args.input_docx, args.info_md, args.output,
            model=args.model, quiet=args.quiet,
        )


if __name__ == '__main__':
    main()
