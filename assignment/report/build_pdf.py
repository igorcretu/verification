"""Builds report.pdf from report.md

    python build_pdf.py            # needs: pip install markdown, and Chrome/Chromium/Edge installed

* The verification plan table (../marb_svp.csv) replaces the line <!-- SVP_TABLE --> of the report.
* Writes report.html and report.pdf next to this script, prints the page count and the number of
  [FILL] markers which are still in the report (the report must have none when it is handed in).
* If no browser is found, open report.html in a browser and print it to PDF (A4).
"""
import csv
import html
import os
import re
import shutil
import subprocess
import sys

import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_PAGES = 15

CSS = """
@page { size: A4; margin: 14mm 14mm 14mm 14mm; }
@page wide { size: A4 landscape; margin: 10mm; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 9.2pt; line-height: 1.32; color: #111; }
h1 { font-size: 17pt; margin: 0 0 6pt 0; }
h2 { font-size: 12.5pt; margin: 11pt 0 3pt 0; border-bottom: 1px solid #999; padding-bottom: 1pt; }
h3 { font-size: 10.5pt; margin: 8pt 0 2pt 0; }
p, li { margin: 2.5pt 0; }
ul, ol { margin: 2pt 0 2pt 14pt; padding: 0; }
code { font-family: Consolas, "Courier New", monospace; font-size: 8.4pt; background: #f2f2f2; padding: 0 1pt; }
pre { font-size: 7.4pt; line-height: 1.2; background: #f6f6f6; border: 1px solid #ddd; padding: 4pt; overflow: hidden; margin: 3pt 0; }
pre code { background: none; font-size: inherit; }
table { border-collapse: collapse; width: 100%; margin: 3pt 0; font-size: 8pt; }
th, td { border: 1px solid #aaa; padding: 1.5pt 3pt; vertical-align: top; text-align: left; }
th { background: #e8e8e8; }
img { max-width: 100%; display: block; margin: 3pt auto; }
blockquote { margin: 3pt 0; padding: 2pt 6pt; border-left: 3px solid #c90; background: #fff7e0; }
.fill { background: #ffe38a; font-weight: bold; }
.wide { page: wide; }
.wide table { font-size: 6.6pt; }
.wide th, .wide td { padding: 1pt 2.5pt; }
"""


def svp_table():
    with open(os.path.join(HERE, "..", "marb_svp.csv"), newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    out = ['<div class="wide"><h3>Verification plan (assignment/marb_svp.csv)</h3><table><tr>']
    out += [f"<th>{html.escape(h)}</th>" for h in rows[0]]
    out.append("</tr>")
    for row in rows[1:]:
        out.append("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in row) + "</tr>")
    out.append("</table></div>")
    return "\n".join(out)


def find_browser():
    for name in ("chrome", "chromium", "chromium-browser", "google-chrome", "msedge"):
        path = shutil.which(name)
        if path:
            return path
    for path in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ):
        if os.path.exists(path):
            return path
    return None


def main():
    with open(os.path.join(HERE, "report.md"), encoding="utf-8") as f:
        text = f.read()

    fills = len(re.findall(r"\[FILL", text))

    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    body = body.replace("<!-- SVP_TABLE -->", svp_table())
    body = re.sub(r"(\[FILL[^\]]*\])", r'<span class="fill">\1</span>', body)

    doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>02207 MARB report</title><style>{CSS}</style></head><body>{body}</body></html>'
    html_path = os.path.join(HERE, "report.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(doc)

    pdf_path = os.path.join(HERE, "report.pdf")
    browser = find_browser()
    if browser is None:
        print("No Chrome/Chromium/Edge found. Open report.html in a browser and print it to PDF.")
        return 1
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    subprocess.run(
        [browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}",
         "file:///" + html_path.replace("\\", "/")],
        check=False, capture_output=True, timeout=180,
    )
    if not os.path.exists(pdf_path):
        print("The browser did not produce a PDF. Open report.html in a browser and print it to PDF.")
        return 1

    pages = None
    try:
        info = subprocess.run(["pdfinfo", pdf_path], capture_output=True, text=True).stdout
        pages = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    except Exception:  # noqa: BLE001
        with open(pdf_path, "rb") as f:
            pages = len(re.findall(rb"/Type\s*/Page[^s]", f.read()))

    print(f"report.pdf: {pages} pages (limit {MAX_PAGES}), {fills} [FILL] marker(s) left")
    if pages > MAX_PAGES:
        print("TOO LONG: shorten the report")
    if fills:
        print("Fill in or remove all [FILL] markers before handing in")
    return 0


if __name__ == "__main__":
    sys.exit(main())
