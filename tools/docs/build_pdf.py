"""Build PDFs of the documents in docs/ (Markdown -> HTML -> PDF with a headless Chrome/Chromium; nothing is downloaded).

    python3 -I tools/docs/build_pdf.py                 # every docs/*.md -> docs/*.pdf
    python3 -I tools/docs/build_pdf.py docs/X.md ...   # selected files

Needs the Python 'markdown' package and google-chrome or chromium on PATH. A leading '---' block may set title, subtitle and date.
Links to other docs/*.md files become links to their PDFs. SVG images (docs/img/*.svg) are inlined so each PDF stands alone.
Copyright 2026 snider967. Licensed under the Apache License, Version 2.0.
"""
import html, os, re, shutil, subprocess, sys, tempfile
import markdown

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOCS = os.path.join(ROOT, 'docs')

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm;
        @bottom-center { content: counter(page) " / " counter(pages); font: 8pt 'DejaVu Sans', sans-serif; color: #666; }
        @top-right { content: string(doctitle); font: 8pt 'DejaVu Sans', sans-serif; color: #888; } }
@page :first { @top-right { content: none; } }
html { font: 10pt/1.45 'DejaVu Serif', 'Liberation Serif', Georgia, serif; color: #1a1a1a; }
body { margin: 0; }
.titlepage { string-set: doctitle content(); border-bottom: 2px solid #7a1f1f; margin-bottom: 1.2em; padding-bottom: .6em; }
.titlepage h1 { font: bold 22pt/1.2 'DejaVu Sans', sans-serif; margin: 0 0 .2em; color: #7a1f1f; }
.titlepage .sub { font: 12pt 'DejaVu Sans', sans-serif; color: #444; }
.titlepage .date { font: 9pt 'DejaVu Sans', sans-serif; color: #666; margin-top: .4em; }
h1, h2, h3 { font-family: 'DejaVu Sans', sans-serif; color: #222; break-after: avoid; }
h1 { font-size: 15pt; margin-top: 1.4em; }
h2 { font-size: 13pt; border-bottom: 1px solid #ccc; padding-bottom: 2px; margin-top: 1.5em; }
h3 { font-size: 11pt; margin-top: 1.2em; }
body > h1:first-of-type { display: none; }
p, li { orphans: 3; widows: 3; }
code { font: 8.6pt 'DejaVu Sans Mono', monospace; background: #f4f1ea; padding: 0 2px; border-radius: 2px; }
pre { background: #f4f1ea; border-left: 3px solid #7a1f1f; padding: 6px 9px; font-size: 8.3pt; line-height: 1.35;
      white-space: pre-wrap; word-break: break-all; break-inside: avoid; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; margin: .6em 0 1em; font-size: 8.8pt; break-inside: auto; }
th, td { border: 1px solid #c9c4b8; padding: 3px 6px; vertical-align: top; }
th { background: #ece6da; font-family: 'DejaVu Sans', sans-serif; font-size: 8.4pt; }
tr { break-inside: avoid; }
td:first-child { white-space: nowrap; }
blockquote { margin: .8em 0; padding: .4em .8em; border: 1px solid #d9a7a7; background: #fbf1f1; }
blockquote p { margin: .2em 0; }
a { color: #7a1f1f; text-decoration: none; }
figure { margin: 1em 0; break-inside: avoid; text-align: center; }
figure svg { max-width: 100%; height: auto; }
figcaption { font: 8.5pt 'DejaVu Sans', sans-serif; color: #555; margin-top: .3em; }
.toc { font-size: 9pt; columns: 2; column-gap: 2em; margin-bottom: 1em; }
.toc ul { list-style: none; padding-left: 1em; margin: 0; }
.toc > ul { padding-left: 0; }
"""


def front_matter(text):
    meta = {}
    m = re.match(r'---\n(.*?)\n---\n', text, re.S)
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(':')
            meta[k.strip()] = v.strip().strip('"')
        text = text[m.end():]
    return meta, text


def inline_svgs(body, base):
    """<p><img alt="caption" src="img/x.svg"></p> -> <figure>(the SVG itself)<figcaption>caption</figcaption></figure>"""
    def rep(m):
        alt, src = m.group(1), m.group(2)
        path = os.path.normpath(os.path.join(base, src))
        if not src.endswith('.svg') or not os.path.isfile(path):
            return m.group(0)
        svg = re.sub(r'<\?xml[^>]*\?>', '', open(path, encoding='utf-8').read())
        return f'<figure>{svg}<figcaption>{alt}</figcaption></figure>'
    return re.sub(r'<p>\s*<img alt="([^"]*)" src="([^"]+)"\s*/?>\s*</p>', rep, body)


def build(md_path, browser):
    meta, text = front_matter(open(md_path, encoding='utf-8').read())
    text = re.sub(r'\]\(([A-Za-z0-9_.-]+)\.md(#[^)]*)?\)', lambda m: f']({m.group(1)}.pdf{m.group(2) or ""})', text)
    md = markdown.Markdown(extensions=['tables', 'fenced_code', 'toc', 'sane_lists'], extension_configs={'toc': {'toc_depth': '2-3'}})
    body = md.convert(text)
    body = inline_svgs(body, os.path.dirname(md_path))
    title = meta.get('title', os.path.splitext(os.path.basename(md_path))[0])
    head = (f'<div class="titlepage"><h1>{html.escape(title)}</h1>'
            + (f'<div class="sub">{html.escape(meta["subtitle"])}</div>' if 'subtitle' in meta else '')
            + (f'<div class="date">{html.escape(meta["date"])}</div>' if 'date' in meta else '') + '</div>')
    toc = f'<div class="toc">{md.toc}</div>' if meta.get('toc', 'yes') != 'no' else ''
    doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
           f'<style>{CSS}</style></head><body>{head}{toc}{body}</body></html>')
    out = os.path.splitext(md_path)[0] + '.pdf'
    with tempfile.TemporaryDirectory() as tmp:
        hp = os.path.join(tmp, 'doc.html')
        open(hp, 'w', encoding='utf-8').write(doc)
        subprocess.run([browser, '--headless=new', '--disable-gpu', '--no-sandbox', '--no-pdf-header-footer',
                        f'--user-data-dir={os.path.join(tmp, "profile")}', '--disable-extensions', '--no-first-run',
                        f'--print-to-pdf={out}', 'file://' + hp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f'{os.path.relpath(out, ROOT)}: {os.path.getsize(out)} bytes')


def main():
    browser = shutil.which('google-chrome') or shutil.which('chromium') or shutil.which('chromium-browser')
    if not browser:
        sys.exit('needs google-chrome or chromium on PATH')
    files = sys.argv[1:] or sorted(os.path.join(DOCS, f) for f in os.listdir(DOCS) if f.endswith('.md'))
    for f in files:
        build(os.path.abspath(f), browser)


if __name__ == '__main__':
    main()
