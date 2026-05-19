"""Command-line interface for auto_tab."""
import sys

def _usage():
    print('Usage:')
    print('  python -m src prepare <input.docx> [--output <dict.json>]')
    print('  python -m src run <dict.json> <input.docx> <output.docx>')
    sys.exit(1)

def main():
    if len(sys.argv) < 2:
        _usage()

    cmd = sys.argv[1]

    if cmd == 'prepare':
        if len(sys.argv) < 3:
            _usage()
        from src.pipeline import do_prepare
        input_docx = sys.argv[2]
        output_json = None
        if len(sys.argv) >= 5 and sys.argv[3] == '--output':
            output_json = sys.argv[4]
        do_prepare(input_docx, output_json)

    elif cmd == 'run':
        if len(sys.argv) != 5:
            _usage()
        from src.pipeline import do_run
        do_run(sys.argv[2], sys.argv[3], sys.argv[4])

    else:
        _usage()

if __name__ == '__main__':
    main()
