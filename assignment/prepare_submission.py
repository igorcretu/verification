"""Assembles the hand-in package and checks that it is complete.

    python assignment/prepare_submission.py

Deliverables of the assignment (LE17): report as PDF (max 15 pages), source code which can be executed in the
Docker environment, coverage reports and the verification plan (CSV).

Output: <repo>/../submission/ (folder) and <repo>/../submission.zip

Run it again after every change. The checklist at the end tells what is still missing.
"""
import os
import re
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(os.path.dirname(REPO), "submission")
ZIP = OUT + ".zip"

TB = os.path.join(HERE, "marb", "src", "tb")
RESULTS = os.path.join(TB, "results")
REPORT_DIR = os.path.join(HERE, "report")

IGNORE = shutil.ignore_patterns(
    "__pycache__", "*.pyc", "sim_build*", "rtl_mut_*", "results", ".venv", "*.vcd", "*.fst", "results.xml", ".pytest_cache",
)

README = """# 02207 Verification of Digital Systems - Memory Arbiter assignment

Contents
  report.pdf                       report
  verification_plan/marb_svp.csv   verification plan (A1)
  coverage_reports/                coverage reports and test results of the runs (see summary.txt)
  code/marb/src/rtl                the DUT
  code/marb/src/tb                 the testbench (README.md describes the files and how to run)
  code/bin/requirements.txt        python packages (course virtual environment)

Run (course Docker container, repository layout as in the course repository):
  source bin/venv.src.me                      # once, creates .venv
  source .venv/bin/activate
  cd marb/src/tb
  make cl_marb_minimal_test                   # one test
  make regression                             # all tests
  bash run_all.sh                             # everything, collects the results in results/
"""


TEXT_EXT = (".py", ".sh", ".me", ".md", ".txt", ".csv", ".sv", ".v", ".json", ".drawio", ".xml", ".log", ".cfg", ".toml")


def to_lf(root):
    """Windows checkouts have CRLF line endings, which break shell scripts and Makefiles on Linux"""
    for folder, _, files in os.walk(root):
        for name in files:
            if name.endswith(TEXT_EXT) or name == "Makefile":
                path = os.path.join(folder, name)
                with open(path, "rb") as f:
                    data = f.read()
                if b"\r\n" in data:
                    with open(path, "wb") as f:
                        f.write(data.replace(b"\r\n", b"\n"))


def copy_tree(src, dst):
    shutil.copytree(src, dst, ignore=IGNORE, dirs_exist_ok=True)
    to_lf(dst)


def pdf_pages(path):
    try:
        info = subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout
        return int(re.search(r"Pages:\s+(\d+)", info).group(1))
    except Exception:  # noqa: BLE001
        with open(path, "rb") as f:
            return len(re.findall(rb"/Type\s*/Page[^s]", f.read()))


def main():
    problems = []
    notes = []

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    # --- code
    copy_tree(os.path.join(HERE, "marb"), os.path.join(OUT, "code", "marb"))
    os.makedirs(os.path.join(OUT, "code", "bin"))
    shutil.copy(os.path.join(REPO, "bin", "requirements.txt"), os.path.join(OUT, "code", "bin"))
    shutil.copy(os.path.join(REPO, "bin", "venv.src.me"), os.path.join(OUT, "code", "bin"))

    # --- verification plan
    os.makedirs(os.path.join(OUT, "verification_plan"))
    shutil.copy(os.path.join(HERE, "marb_svp.csv"), os.path.join(OUT, "verification_plan"))

    # --- coverage reports and results
    cov_out = os.path.join(OUT, "coverage_reports")
    os.makedirs(cov_out)
    if os.path.isdir(RESULTS) and any(f.endswith("_cov.txt") for f in os.listdir(RESULTS)):
        for f in sorted(os.listdir(RESULTS)):
            full = os.path.join(RESULTS, f)
            if os.path.isfile(full) and (f.endswith(("_cov.txt", "_cov.xml", ".log", ".results.xml")) or f in ("summary.txt",)):
                shutil.copy(full, cov_out)
        summary = os.path.join(RESULTS, "summary.txt")
        if os.path.exists(summary):
            with open(summary, encoding="utf-8") as f:
                text = f.read()
            bad = [line for line in text.splitlines() if "CHECK THE LOG" in line]
            if bad:
                problems.append("tests with an unexpected result (see summary.txt):\n    " + "\n    ".join(bad))
        else:
            problems.append("results/summary.txt is missing, run: bash run_all.sh")
    else:
        problems.append("no coverage reports: run 'bash run_all.sh' in assignment/marb/src/tb (Docker) and rerun this script")

    # --- report
    report_pdf = os.path.join(REPORT_DIR, "report.pdf")
    report_md = os.path.join(REPORT_DIR, "report.md")
    with open(report_md, encoding="utf-8") as f:
        md = f.read()
    fills = len(re.findall(r"\[FILL", md))
    if fills:
        problems.append(f"report.md still has {fills} [FILL] marker(s)")
    if "[State where, how and when" in md:
        problems.append("report.md: the section 'Use of generative AI' is still a placeholder; the course requires the statement")
    if "[names and student numbers]" in md or "[list the tasks" in md:
        problems.append("report.md: group members / who-did-what are not filled in")
    if os.path.exists(report_pdf):
        shutil.copy(report_pdf, os.path.join(OUT, "report.pdf"))
        pages = pdf_pages(report_pdf)
        notes.append(f"report.pdf: {pages} pages")
        if pages > 15:
            problems.append(f"report.pdf has {pages} pages, the maximum is 15")
        if os.path.getmtime(report_pdf) < os.path.getmtime(report_md):
            problems.append("report.pdf is older than report.md: run 'python assignment/report/build_pdf.py'")
    else:
        problems.append("report.pdf is missing: run 'python assignment/report/build_pdf.py'")

    with open(os.path.join(OUT, "README.txt"), "w", encoding="utf-8") as f:
        f.write(README)

    to_lf(OUT)

    # --- zip
    if os.path.exists(ZIP):
        os.remove(ZIP)
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(OUT):
            for name in files:
                full = os.path.join(root, name)
                z.write(full, os.path.relpath(full, OUT))

    print(f"package: {OUT}\nzip:     {ZIP} ({os.path.getsize(ZIP) // 1024} kB)")
    for n in notes:
        print("  " + n)
    print()
    if problems:
        print(f"NOT READY - {len(problems)} item(s) to fix:")
        for p in problems:
            print("  - " + p)
        return 1
    print("READY: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
