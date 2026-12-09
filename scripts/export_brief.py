"""Export the short team Markdown to printable HTML using only the standard library.

This document-specific exporter supports its headings, lists, table and links.
Markdown remains the canonical source; the generated HTML is for the meeting.
"""
from pathlib import Path
import hashlib
import html
import re

ROOT = Path(__file__).resolve().parents[1]


def inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r'\[([^]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    return re.sub(r'`([^`]+)`', r'<code>\1</code>', text)


def main() -> None:
    source = ROOT / 'docs/TEAM_BRIEF.md'
    body, table, listing = [], False, False
    for line in source.read_text(encoding='utf-8').splitlines():
        if not line.startswith('|') and table:
            body.append('</table>')
            table = False
        if not line.startswith('- ') and listing:
            body.append('</ul>')
            listing = False
        if line.startswith('|'):
            if set(line.replace('|', '').strip()) <= {'-', ' ', ':'}:
                continue
            header = not table
            if header:
                body.append('<table>')
                table = True
            tag = 'th' if header else 'td'
            body.append('<tr>' + ''.join(f'<{tag}>{inline(c.strip())}</{tag}>' for c in line.strip('|').split('|')) + '</tr>')
        elif line.startswith('!['):
            # Bundle the reviewed, local SVG so the overview remains portable.
            body.append((ROOT / 'docs/assets/pipeline.svg').read_text(encoding='utf-8'))
        elif line.startswith('#'):
            level = len(line) - len(line.lstrip('#'))
            body.append(f'<h{level}>{inline(line[level:].strip())}</h{level}>')
        elif line.startswith('- '):
            if not listing:
                body.append('<ul>')
                listing = True
            body.append('<li>' + inline(line[2:]) + '</li>')
        elif line.strip():
            body.append('<p>' + inline(line) + '</p>')
    if table:
        body.append('</table>')
    if listing:
        body.append('</ul>')
    checksum = hashlib.sha256(source.read_bytes()).hexdigest()
    page = '<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
    page += '<title>Il progetto in tre minuti</title><style>body{font:16px/1.5 system-ui;color:#183346;max-width:1000px;margin:32px auto;padding:0 24px}h1{font-size:30px}h2{font-size:21px;margin-top:24px}svg{width:100%;height:auto}table{border-collapse:collapse;width:100%}td,th{padding:7px 12px;border-bottom:1px solid #d8e1e9;text-align:left}th{background:#edf4f8}code{font-size:.9em}a{color:#176683}@media print{body{margin:0;font-size:11pt}h2,svg,table{break-inside:avoid}a{color:inherit}}</style>'
    page += f'<!-- Generated from TEAM_BRIEF.md SHA-256 {checksum}; edit Markdown, then rerun scripts/export_brief.py. -->'
    page += ''.join(body) + '</html>'
    destination = ROOT / 'docs/TEAM_BRIEF.html'
    destination.write_text(page, encoding='utf-8')
    print(destination)


if __name__ == '__main__':
    main()
