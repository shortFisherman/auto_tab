"""Command-line interface for auto_tab."""
import argparse

from src.pipeline import do_prepare, do_run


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

    args = parser.parse_args()

    if args.command == 'prepare':
        do_prepare(args.input_docx, args.output, quiet=args.quiet)
    elif args.command == 'run':
        do_run(args.dict_path, args.input_docx, args.output_docx, quiet=args.quiet)


if __name__ == '__main__':
    main()
