# Fixes for the Overleaf report (Group 11)

The Overleaf report is based on an earlier snapshot of the project. Everything below makes it consistent with the code and
the results that are handed in (`assignment/marb/src/tb/results`). Do the items in this order, most important first.

## 1. Title page: only one author is listed (must fix)

```latex
Igor Cretu - s260379\\
Stefan Buzu - s260383\\
Elias Adawi - s194748\\
```

## 2. "Use of Generative AI" understates the use of AI (must fix)

The text says AI "explained the specification", "assisted with the verification plan", and fixed the English. In this
project the AI assistant (Claude Code) also wrote and debugged the testbench code, the tests, the checkers, the scripts and
the report text. The course requires an accurate statement, and the title page says the work is "our own independent and
original work", so the two must agree. Replace the section text with something like this (edit it to what you really did):

```latex
An AI coding assistant (Claude Code) was used during this assignment. It was used to explain the specification, to
help write and debug the testbench code (integration of the uVCs, the checkers, the reference model, the coverage, the
tests and the scripts for running the simulations), to help draft the verification plan, and to draft and revise the
report text. The group directed the work, ran the simulations in the course Docker environment, reviewed the results and
the code, and is responsible for the content. Overleaf editing and language correction (English is not our native
language) was also done with AI support.
```

Also fix the typo "out native language" -> "our native language".

## 3. Numbers must match the handed-in results

The report quotes an earlier run. The handed-in `results/` folder is from the later complete run (course container,
Icarus 12). Replace:

A4 table (Table 5):

```latex
Small (2 $\times$ 3)   &    8 &   490 & 43.3 & 83.3 & 50 & 33.3 \\
Medium (10 $\times$ 10) & 145 &  1253 & 75.0 & 100  & 75 & 66.7 \\
Default                &   62 &   638 & 51.7 & 98.6 & 50 & 66.7 \\
Long (40 $\times$ 20)  & 1124 & 19216 & 85.0 & 100  & 75 & 100  \\
Large (60 $\times$ 20) & 2046 & 26688 & 85.0 & 100  & 75 & 100  \\
```

* A4 "Coverage analysis": "(10 and 7 occurrences respectively)" -> "(4 and 9 occurrences respectively)".
* A4: "the long run reaches 85%, whereas the large run reaches 81.7%" -> "the long and the large run both reach 85%,
  which is the reachable maximum (the unreachable cross bins and the BUG-1 priority bins)". Keep the remark that
  independent runs differ because the seeds differ.
* A6: "3683 successful comparisons" -> "3395 successful comparisons" (minimal 10 + random 8, 145, 62, 1124, 2046).
* The MIF delay coverage "only 25% for the MIF instance" is still correct.

## 4. A1: the plan has 28 entries, not 27

`marb_svp.csv` has 28 entries; Table 1 has 27 rows because the parameter entry is missing. Either add the row

```latex
Params & ADDR\_WIDTH / DATA\_WIDTH & Parameter coverage; width independent checks & L & D \\
```

and say "28-entry plan", or write "the summary omits the optional parameter entry". Also the first table has the header row
twice (remove one of the two "ID Requirement ..." rows).

## 5. A2: the SDT default width is already 8

The course updated the SDT uVC on 23 Nov: the default `ADDR_WIDTH`/`DATA_WIDTH` of `cl_sdt_config` is 8, not 1. In the
uVC options table change "Address/data width: 1 | 8 for both" to "Address/data width: 8 (provided default) | set from the DUT
parameters (A8)".

## 6. Statements that are no longer true (the project has more than the report says)

The report says the scope is A1-A7, but the handed-in code and results also contain A8 (multiple ack checker as a
separate component, mutated-RTL tests of the checkers, parametrization, parameter coverage). A grader who reads the code
will find it. Fix the sentences that deny it:

* A5, last paragraph: replace "The current validation therefore does not demonstrate every checker firing in a hardware
  simulation." with "Section A8 shows the other checkers firing in simulation. Only PR5, sSDT PR1 and PR2 and the provided
  APB checker have no negative test."
* A7 "Checker validation": replace "Further negative simulation tests would strengthen confidence in ARB2--ARB8." with
  "In addition, every arbitration assertion was verified in simulation against mutated RTL with one deliberate bug each
  (ARB1--ARB7), and ARB8 with a negative test (Section A8). Each checker passes the correct RTL and fails its mutant."
* A6, last paragraph: add "A wrong CRC polynomial in the RTL and a fault injected into the reference model are both
  caught by the scoreboard (Section A8)."
* Introduction: replace "The scope of this report is limited to the mandatory tasks A1--A7." with "The report covers the
  mandatory tasks A1--A7 and the additional tasks A8."
* Conclusion: "the absence of an independent end-of-test transaction completeness check" stays true, keep it.

## 7. Add a short A8 section (recommended, about one page)

Add after A7 (the numbers are from `results/` and `assignment/report/report.md`, section 10):

```latex
\section{A8 -- Additional Tasks}

\textbf{A8: Closed Coverage.} The merge of the 20 coverage databases gives: parameter coverage 100\%, SDT full
transaction 100\%, sSDT CRC data 100\%, register covergroup 85\%, SDT delay 75\%. The directed priority sweep closes all
priority orderings and ties, the large random run closes the SDT cross and the CRC corner bins, and nine runs with
ADDR\_WIDTH in \{4, 8, 12\} and DATA\_WIDTH in \{4, 8, 16\} close the parameter coverage. The remaining bins are not
closable: the enable/mode cross for enable $=0$ (guard of the mode coverpoint), the minimum bins of the CIF1 and CIF2
priorities (BUG-1) and delay bin 0 (the latency is at least one clock cycle).

\textbf{Multiple ACK checker.} \texttt{cl\_marb\_multi\_ack\_checker} is a separate checker component. It samples the ack
signals of the three CIFs every cycle and checks that at most one is acknowledged (ARB2, DR08).

\textbf{Verification of the checkers.} Each assertion was tested against mutated copies of the RTL with one deliberate
bug each (\texttt{tools/make\_mutants.py}, \texttt{make <test> RTL\_VERSION=rtl\_mut\_<name>}), a fault injected into the
reference model, and negative tests that force protocol violations. All checkers pass the correct RTL (no violation in any
functional run) and fail their own mutant:

\begin{tabular}{lll}
Assertion & Exercised by & Result \\ \hline
ARB1 priority order     & static order reversed        & detected \\
ARB2 single ack         & all CIFs acknowledged        & detected \\
ARB3 handshake          & CIF ack without MIF ack      & detected \\
ARB4 MIF shows CIF      & inverted MIF write data      & detected \\
ARB5 not while disabled & enable bit ignored           & detected \\
ARB6 needs a request    & access without request       & detected \\
ARB7 CRC valid at ack   & CRC valid only for reads     & detected \\
Scoreboard (DR14)       & CRC polynomial 0x09          & detected \\
Scoreboard              & faulty reference model       & detected \\
ARB8 not aborted        & request withdrawn (neg. test) & detected \\
SDT PR1--PR4            & violations forced            & detected \\
sSDT PR3                & data forced non-zero         & detected \\
\end{tabular}

Not exercised: SDT PR5 and sSDT PR2 (an X value makes the monitors of the uVC fail), sSDT PR1 (the provided checker is
stopped in reset) and the provided APB checker. The seed of every run and the tool versions are stored in
\texttt{results/}, a run is repeated with \texttt{COCOTB\_RANDOM\_SEED=<seed>}.
```

## 8. Before you upload

* Compile in Overleaf and check **at most 15 pages** (the title page counts).
* Export the PDF from Overleaf. It replaces `report.pdf` in the package (the package script `prepare_submission.py` copies
  `assignment/report/report.pdf`; copy the Overleaf PDF over it and run the script again, or add it to the zip by hand).
* The alternative if time runs out: `assignment/report/report.pdf` (12 pages) is already complete and consistent with the
  code. It still needs the AI statement (section 14 of `report.md`) and `build_pdf.py` run again.
