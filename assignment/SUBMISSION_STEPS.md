# Submission steps (deadline: Tuesday 1 December 2026, 23:59:59)

Hand in: report (PDF, max 15 pages), code (must run in the Docker environment), coverage reports, verification plan (CSV).

## Already done
* Testbench, checkers, coverage, tests, verification plan (`marb_svp.csv`).
* All simulations were run **in the course Docker environment** (Ubuntu 24.04, Icarus Verilog 12.0, Python 3.12.3, the pinned packages of `bin/requirements.txt`): 30 simulations: 19 functional runs pass, the 2 BUG-1 demos fail as intended, and 9 inverse tests (mutated RTL, faulty reference model) are detected by the checkers (`results/summary.txt` says `ok` on every line). Seeds and versions are stored in `results/`.
* Results, logs, coverage reports, merged coverage and waveforms are in `assignment/marb/src/tb/results/`.
* The report (`assignment/report/report.md`, 12 pages) contains all results, figures and answers, the group members and who did what. Its numbers come from `results/` (`python assignment/report/update_results.py` refreshes them after a new run).

## You still have to do
1. **Write the section "Use of generative AI"** at the end of `assignment/report/report.md`: where, how and when AI tools were used. The course requires it, undisclosed use is penalised. It has to describe what really happened.
2. **Build the PDF** (needs `pip install markdown` and Chrome/Edge): `python assignment/report/build_pdf.py`. It prints the page count (max 15) and the number of `[FILL]` markers left.
3. **Assemble the package:** `python assignment/prepare_submission.py`. It prints `READY` when everything is in place, otherwise it lists what is missing. It writes LF line endings into the package (see below). Upload `submission.zip` to DTU Learn.
4. **Presentation (7 Dec):** `assignment/presentation_outline.md`.

## Optional: run it again yourself in the course container
```
git clone https://github.com/igorcretu/verification.git repo     # inside the container
cd repo && source bin/venv.src.me && source .venv/bin/activate
cd assignment/marb/src/tb && bash run_all.sh && cat results/summary.txt
```
**Do not copy the folder from Windows into the container** (`docker cp`): a Windows checkout has CRLF line endings, and the shell scripts and the venv setup then fail with errors like `.venv/bin/pip3: No such file`. Clone inside the container instead (or run `find . -type f \( -name '*.sh' -o -name '*.py' -o -name '*.me' -o -name Makefile \) -exec sed -i 's/\r$//' {} +`). After a new run, `python assignment/report/update_results.py` and `build_pdf.py` update the report.

## Useful
* Waveform of any run: `surfer assignment/marb/src/tb/results/waves/<run>.fst` (or gtkwave).
* Coverage viewer: `pyucis-viewer assignment/marb/src/tb/results/merged_cov.xml`.
* Rebuild the figures: `python tools/plot_waves.py` (needs a VCD, see its docstring), `python tools/plot_tb_diagram.py out.png`.
