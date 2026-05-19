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
    model: str | None = None,
    api_base: str | None = None,
    quiet: bool = False,
) -> None:
    """Prepare -> AI fill template -> Run, end to end."""
    load_dotenv()

    # API key: AI_API_KEY first, then DEEPSEEK_API_KEY for backwards compat
    api_key = os.environ.get('AI_API_KEY') or os.environ.get('DEEPSEEK_API_KEY', '')
    if not api_key:
        print('Error: AI_API_KEY environment variable is not set.', file=sys.stderr)
        print('', file=sys.stderr)
        print('Set one of:', file=sys.stderr)
        print('  AI_API_KEY           (generic, works with any provider)', file=sys.stderr)
        print('  DEEPSEEK_API_KEY     (DeepSeek-specific fallback)', file=sys.stderr)
        print('', file=sys.stderr)
        print('Via environment:  set AI_API_KEY=your-key          (Windows)', file=sys.stderr)
        print('                  export AI_API_KEY=your-key        (Linux/Mac)', file=sys.stderr)
        print('Or create .env:   AI_API_KEY=your-key', file=sys.stderr)
        sys.exit(1)

    # Model: CLI arg > AI_MODEL env > default deepseek-chat
    effective_model = model or os.environ.get('AI_MODEL', 'deepseek-chat')

    # Base URL: CLI arg > AI_BASE_URL env > default DeepSeek
    effective_base = api_base or os.environ.get('AI_BASE_URL', 'https://api.deepseek.com')

    if not os.path.exists(info_md):
        print(f'Error: Info document not found: {info_md}', file=sys.stderr)
        sys.exit(1)

    template_path = _template_path(input_docx)

    print(f'Step 1/3: Preparing template -> {template_path}')
    do_prepare(input_docx, template_path, quiet=quiet)

    print(f'Step 2/3: AI filling template from {info_md} ...')
    print(f'  API: {effective_base}  Model: {effective_model}')
    filled = ai_fill_template(
        template_path, info_md,
        api_key=api_key, base_url=effective_base, model=effective_model,
    )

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
    auto.add_argument('--model', default=None, help='Model name (env: AI_MODEL, default: deepseek-chat)')
    auto.add_argument('--api-base', default=None, help='API base URL (env: AI_BASE_URL, default: DeepSeek)')
    auto.add_argument('--quiet', '-q', action='store_true', help='Suppress per-cell output')

    args = parser.parse_args()

    if args.command == 'prepare':
        do_prepare(args.input_docx, args.output, quiet=args.quiet)
    elif args.command == 'run':
        do_run(args.dict_path, args.input_docx, args.output_docx, quiet=args.quiet)
    elif args.command == 'auto':
        _do_auto(
            args.input_docx, args.info_md, args.output,
            model=args.model, api_base=args.api_base, quiet=args.quiet,
        )


if __name__ == '__main__':
    main()
