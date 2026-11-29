# Submission steps (deadline: Tuesday 1 December 2026, 23:59:59)

Hand in: report (PDF, max 15 pages), code (must run in the Docker environment), coverage reports, verification plan (CSV).

1. **Run everything in the course Docker container** (repository cloned there, `source bin/venv.src.me`, then `source .venv/bin/activate`):
   ```
   cd assignment/marb/src/tb
   make cl_marb_minimal_test        # first, to catch errors early
   bash run_all.sh                  # all tests + experiments, results in ./results
   cat results/summary.txt          # every line must say "ok"
   ```
   If a test fails: read `results/<name>.log`, fix it. Send the error to your helper if you get stuck.
2. **Collect the evidence for the report** (all in `results/`):
   * waveform of `minimal` (`results/waves/`, open with surfer or gtkwave): write + read, static order CIF0 > CIF1 > CIF2, dynamic order CIF1 > CIF2 > CIF0
   * `minimal_cov.txt` ("A3: Basic UVC coverage" and "A3: Basic register coverage"), `random*_cov.txt` ("A4 Coverage", 3 sizes), `merged_cov.xml` (`pyucis-viewer`) for "A8: Closed Coverage"
   * updated testbench diagram (edit `assignment/mem_arb_tb_diagram.drawio`, export as an image)
3. **Fill the report** `assignment/report/report.md`: every `[FILL ...]` marker, group names, who did what, and the section "Use of generative AI" as the course requires. Put the images next to `report.md` and include them with `![caption](file.png)`.
4. **Build the PDF and check the length:** `pip install markdown` then `python assignment/report/build_pdf.py` (needs Chrome/Edge). It prints the page count; it must be at most 15 and have no `[FILL]` left.
5. **Assemble the package:** `python assignment/prepare_submission.py`. It prints `READY` when everything is in place, otherwise it lists what is missing. Upload `submission.zip` (or its contents) to DTU Learn.
6. **Presentation (7 Dec):** `assignment/presentation_outline.md`.

If `results/summary.txt` shows a test with `CHECK THE LOG`, the report must either explain it (a real RTL finding) or the testbench must be fixed.
