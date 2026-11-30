# 02207 Verification of Digital Systems - Memory Arbiter assignment

Igor Cretu (260379), Stefan Buzu (260383), Elias Adawi (194748)

PyUVM / cocotb testbench for a memory arbiter (MARB): verification plan, UVC integration, functional coverage,
random tests, protocol checkers, reference model + scoreboard and a pin level arbitration checker.

## Contents

| Path | Content |
|---|---|
| `assignment/marb/src/rtl` | The DUT (provided) |
| `assignment/marb/src/tb` | The testbench, see its `README.md` for the files and how to run the tests |
| `assignment/marb/src/tb/results` | Results of the simulations: summary, logs, coverage reports, merged coverage, waveforms |
| `assignment/marb_svp.csv` | Verification plan (A1) |
| `assignment/report` | The report (`report.md`) and the scripts that build the PDF and update its numbers |
| `assignment/presentation_outline.md` | Outline of the presentation |
| `assignment/SUBMISSION_STEPS.md` | How the hand-in package is built |
| `bin` | Python requirements and the virtual environment script of the course |

## Run (course Docker container)

```
git clone https://github.com/igorcretu/verification.git repo
cd repo
source bin/venv.src.me          # creates .venv with the packages of bin/requirements.txt
source .venv/bin/activate
cd assignment/marb/src/tb
make cl_marb_minimal_test       # one test
bash run_all.sh                 # everything, results in ./results (summary in results/summary.txt)
```

Clone inside the container: a Windows checkout has CRLF line endings, which break the shell scripts.

## Results

`bash run_all.sh` runs 30 simulations in the course environment (Icarus Verilog 12.0, Python 3.12, cocotb 2.0.0, pyuvm 4.0.1,
pyvsc 0.8.8): 19 functional runs pass (4,275 transactions compared, no scoreboard mismatch, no checker violation), two demo
tests fail on purpose, and nine inverse tests are detected: seven mutated copies of the RTL with one bug each for the
arbitration checkers, a wrong CRC polynomial and a faulty reference model (the scoreboard has to fail). The seed of every run and
the tool versions are stored in `assignment/marb/src/tb/results`, a run is repeated with `COCOTB_RANDOM_SEED=<seed>`.

The demo tests demonstrate an RTL bug found in the arbiter: a client with the dynamic priority 0 is dropped from the priority
list (`single_sort.sv` inserts a value only if it is larger than the cleared value 0), see the report, section 9.
