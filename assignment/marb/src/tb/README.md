# Memory Arbiter testbench

PyUVM / cocotb testbench for the Memory Arbiter (`../rtl`). Run everything inside the course Docker
container with the virtual environment active (`source bin/venv.src.me` once, then `source .venv/bin/activate`
from the repository root).

## Running

**Everything in one go:** `bash run_all.sh` runs all tests, the transaction-count experiments and a non-default width run, and collects logs, results, coverage reports and waveforms in `results/` (summary in `results/summary.txt`).

Individual tests:

```
cd assignment/marb/src/tb

make cl_marb_minimal_test        # A2: read/write in static and dynamic mode (waveform in sim_build/)
make cl_marb_prio_sweep_test     # directed: all priority orderings, ties, value ranges (coverage closure)
make cl_marb_random_test         # A4: fully random test
make cl_marb_random_test MARB_NUM_CONFIGS=50 MARB_MAX_TRANS=20   # scale the amount of random stimuli
make cl_marb_random_long_test    # 40 configurations, up to 20 transactions per client
make cl_marb_pending_test        # requests issued while the arbiter is disabled complete after enabling (DR15)
make cl_marb_sdt_checker_test    # negative test: the SDT checkers detect protocol violations
make cl_marb_neg_test            # negative test: ARB8 (aborted request) and sSDT PR3
make regression                  # all tests/cl_marb_*_test.py
make coverage                    # merge the coverage of sim_build/*.xml and open PyUCIS-viewer
make cl_marb_zero_prio_demo         # expected to FAIL, demonstrates RTL finding BUG-1 (priority 0 drops a client)
make cl_marb_dyn_default_prio_demo   # expected to FAIL, BUG-1 without writing the priorities (not in the regression)
make cl_marb_random_test MARB_ALLOW_ZERO_PRIO=1   # random test with priority 0 for CIF1/CIF2, fails because of BUG-1

make ADDR_WIDTH=12 DATA_WIDTH=16 cl_marb_random_test   # other DUT parameters
```

Reproducible runs: the seed of every run is in `results/summary.txt` and the versions in `results/versions.txt`.
`COCOTB_RANDOM_SEED=<seed> make <test>` repeats a run, `SEED=<seed> bash run_all.sh` seeds all runs.

Inverse tests (A8.3), a checker has to fail the RTL with its bug:

```
python tools/make_mutants.py ../rtl ..          # creates ../rtl_mut_arb1 ... ../rtl_mut_crc
make cl_marb_prio_sweep_test RTL_VERSION=rtl_mut_arb1   # expected to fail with ARB1
MARB_INJECT_REF_FAULT=1 make cl_marb_minimal_test       # wrong reference model, the scoreboard has to fail
```

Each test writes `sim_build/<test>_cov.txt` (coverage report) and `sim_build/<test>_cov.xml`.
Scripts in `tools/` run without a simulator: `timing_checker_model_test.py` (timing checker against a Python model of
the arbiter), `sdt_checker_unit_test.py` (SDT checker), and `pyvsc_unit_check.py` (needs the
Python packages of `bin/requirements.txt`).

## Files

| File | Content |
|---|---|
| `cl_marb_tb_config.py` | Configuration object: one config for each UVC (3 CIF producers, MIF consumer, CRC sSDT) |
| `cl_marb_tb_base_test.py` | Base test: clock, reset, interfaces and their connection to the DUT, coverage report |
| `cl_marb_tb_env.py` | Environment: agents, reference model, MIF-CRC connector, scoreboard, checkers |
| `cl_marb_tb_virtual_sequencer.py` | Virtual sequencer with the register access functions |
| `cl_marb_tb_base_seq.py` | Base virtual sequence: `configure`, `check_registers`, client/MIF helpers, register coverage sampling |
| `cl_marb_coverage.py` | Register covergroup (A3) and parameter covergroup (A8) |
| `cl_marb_seq_item.py` | SDT item extended with the CRC8 checksum |
| `cl_marb_ref_model.py` | Reference model: CRC8 of `{addr, data}` |
| `cl_marb_mif_crc_connector.py` | Combines the MIF SDT item and the CRC sSDT item |
| `cl_marb_scb.py` | Scoreboard |
| `cl_marb_timing_checker.py` | Pin level arbitration checker (A7), ARB1 and ARB3-ARB8 |
| `cl_marb_multi_ack_checker.py` | Multiple acknowledge checker (A8.2), ARB2 |
| `uvc/sdt/sdt_if_assertions.py` | SDT protocol checker (A5) |
| `vseqs/`, `tests/` | Virtual sequences and tests |
| `tools/make_mutants.py` | Creates the mutated RTL copies for the verification of the checkers (A8.3) |
| `tools/` | Simulator-free checks of the timing checker, the SDT checker, the pyvsc code; `plot_waves.py` (waveform figures from a VCD: `make cl_marb_minimal_test FST=-vcd`), `plot_tb_diagram.py`, `cov_summary.py` |
| `results/` | Output of `bash run_all.sh`: summary, logs, coverage reports (txt/xml), merged coverage, waveforms |

## Notes

* The testbench reads `ADDR_WIDTH` and `DATA_WIDTH` from the DUT. The SDT coverage bins scale with the width.
* The tests configure the arbiter through `configure()`: disable, write priorities, wait the sort time, enable.
* The CRC agent is passive, the scoreboard only needs its monitor.
