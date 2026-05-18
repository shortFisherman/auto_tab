"""Command-line interface for auto_tab."""
import sys
from auto_tab.scanner import run as scan_run
from auto_tab.engine import run as fill_run

def main():
    if len(sys.argv) < 2:
        print('Usage:')
        print('  python -m auto_tab scan <input.docx> [--output <dict.json>]')
        print('  python -m auto_tab fill <dict.json> <input.docx> <output.docx>')
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == 'scan':
        if len(sys.argv) < 3:
            print('Usage: python -m auto_tab scan <input.docx> [--output <dict.json>]')
            sys.exit(1)
        input_docx = sys.argv[2]
        output_json = None
        if len(sys.argv) >= 5 and sys.argv[3] == '--output':
            output_json = sys.argv[4]
        scan_run(input_docx, output_json)

    elif cmd == 'fill':
        if len(sys.argv) != 5:
            print('Usage: python -m auto_tab fill <dict.json> <input.docx> <output.docx>')
            sys.exit(1)
        fill_run(sys.argv[2], sys.argv[3], sys.argv[4])

    else:
        print(f'Unknown command: {cmd}')
        sys.exit(1)

if __name__ == '__main__':
    main()
