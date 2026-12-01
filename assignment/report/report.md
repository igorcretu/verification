# 02207 Verification of Digital Systems - Memory Arbiter assignment

**Group:** Igor Cretu (260379), Stefan Buzu (260383), Elias Adawi (194748)

**Who did what:** All three group members worked together on all tasks: the verification plan (A1), the integration of the UVCs (A2), the coverage (A3), the random tests (A4), the protocol checkers (A5), the reference model and scoreboard (A6), the timing checker (A7), the additional tasks (A8), the report and the presentation.

## 1 Verification strategy

The Memory Arbiter (MARB) is verified with a coverage driven constrained random testbench (PyUVM, cocotb, pyvsc, simulator Icarus).

* **Stimulus:** one SDT producer agent per client interface (CIF0-2) and an SDT consumer agent on the memory interface (MIF) that acknowledges the requests. The APB interface is driven through the register functions of the virtual sequencer. Tests are directed (minimal, priority sweep) and random.
* **Checking** is done on three levels. Protocol checkers (SDT, sSDT, APB) on all interfaces. A transaction level reference model and scoreboard check the data path and the CRC8. A pin level timing checker checks the arbitration, which has only a temporal effect and can not be seen on transaction level.
* **Coverage:** the UVC covergroups, a register covergroup (control and dynamic priority register) and a parameter covergroup. Coverage and checkers are mapped to the requirements in the verification plan (section 2).

![Fig. 1: Memory Arbiter testbench with the SDT and sSDT UVCs, the reference model, the MIF-CRC connector, the scoreboard and the checkers](figures/tb_diagram.png)

*Fig. 1: Testbench after A2 and A6 (updated version of the assignment's Fig. 5.1). Yellow: integrated or written in this assignment.*

## 2 A1 Verification plan

The plan (28 entries) is in `assignment/marb_svp.csv`. It maps every design requirement DR01-DR14, the register behaviour and the SDT/sSDT protocol requirements to coverage and a checker that exists in the testbench.

<!-- SVP_TABLE -->

**How did you choose the verification priority?** The priority follows what a violation does to the system. *High:* the requirement decides whether data reaches the memory correctly or the system keeps working: arbitration (DR04-DR10), the data path and CRC (DR03, DR13, DR14), the register interface and the protocols (DR11, DR12, SDT1-3, PR1-3), because a protocol violation corrupts or hangs the interface and everything else relies on it. *Medium:* requirements that are covered implicitly by every test or only have an indirect effect (DR02 clock, APB response). *Low:* requirements that do not change the behaviour of the default design (parameters, which are a bonus task). Requirements that need a lot of effort for little extra confidence (reset in the middle of traffic) are listed as known gaps instead of being hidden.

## 3 A2 Integration of the UVCs

**UVC configuration options.**

| UVC | Option | Default | Changed? |
|---|---|---|---|
| SDT | `ADDR_WIDTH`, `DATA_WIDTH` | 8 (default of the provided UVC) | Set from the DUT parameters (A8); the width also sets the sequence item widths through a factory override |
| SDT | `driver` (PRODUCER / CONSUMER) | None | Yes, PRODUCER for CIF0-2, CONSUMER for the MIF |
| SDT | `is_active`, `vif` | ACTIVE, None | `vif` is set by the base test |
| SDT | `num_consumer_seq` | None (infinite) | No, the consumer response sequence runs until the test stops it |
| SDT | `enable_transaction_coverage`, `enable_delay_coverage`, `seq_item_override`, `rd_data_no_ack_value` | True, True, DEFAULT, 'X' | No |
| sSDT | `driver_type`, `is_active`, `vif`, `DATA_WIDTH` | None, ACTIVE, None, 8 | Passive CRC agent, only the monitor and coverage are used |

**Sequences provided.** SDT: `cl_sdt_single_seq` (one item, with delay), `cl_sdt_single_zd_seq` (zero delay), `cl_sdt_count_seq` (random number of random items) and `cl_sdt_consumer_rsp_seq` (the consumer side: random responses and ack delays). sSDT: `cl_ssdt_basic_seq` (sends the item as is) and `cl_ssdt_default_seq` (randomizes the item).

**Integration.** (1) `cl_marb_tb_config` holds one configuration object per UVC. (2) The base test creates the SDT and sSDT interfaces, sets the widths, assigns them to the configurations and connects them to the `c0_*`, `c1_*`, `c2_*`, `m_*` and `crc_*` pins. (3) The environment creates the agents and gives each its configuration through the ConfigDB. (4) The agent sequencers are connected to the virtual sequencer. The minimal test (`cl_marb_minimal_test`) writes and reads through CIF0 and CIF1 in static and dynamic mode, and lets all three clients request at the same time to show the priority order.

The updated testbench diagram is Fig. 1 (section 1).

**Waveforms of `cl_marb_minimal_test`** (simulated with Icarus Verilog; the files are in `results/waves/`). The internal priority list of the arbiter is shown to make the mode visible.

![Fig. 2: static priority](figures/wave_static_burst.png)

*Fig. 2: Static mode (control register = 1). All three clients write at the same time and are served in the order CIF0 (addr 0x01), CIF1 (0x02), CIF2 (0x03); the priority list is CIF0, CIF1, CIF2. The CRC valid pulse coincides with each MIF acknowledge.*

![Fig. 3: dynamic priority](figures/wave_dynamic_burst.png)

*Fig. 3: Dynamic mode (control register = 3) with the priorities 10/200/100. The priority list is CIF1, CIF2, CIF0, and the clients are served in that order (addr 0x05, 0x06, 0x04).*

![Fig. 4: complete run of the minimal test](figures/wave_minimal_full.png)

*Fig. 4: Complete run of `cl_marb_minimal_test` with write and read transactions in both modes. Static mode (control register = 1): a write (MIF `wr`, addr 0x10) at 50 ns and a read (MIF `rd`, addr 0x10) at 65 ns through CIF0, then the burst of Fig. 2. Then the arbiter is disabled (register = 0), the mode and the priorities are written (register = 2, the APB writes at 155 ns, the priority list is updated at 155 ns and 195 ns) and the arbiter is enabled in dynamic mode (register = 3): a write (addr 0x20) at 245 ns and a read (addr 0x20) at 260 ns through CIF1, then the burst of Fig. 3.*

## 4 A3 Coverage

**A3: Basic UVC coverage** (`cl_marb_minimal_test`: 10 transactions, each seen by a client monitor and by the MIF monitor, and 10 CRC items; full report `results/minimal_cov.txt`):

| Covergroup (all agents) | Coverage | What is missing |
|---|---|---|
| SDT `cg_fulltrans` | 62.5 % | addr: med, high; cross 3 of 18 bins |
| SDT `cg_delays` | 50 % | bins 0, >15 |
| sSDT `cg_ssdt.cp_data` (CRC) | 33.3 % | bins data_0, data_max |

**Is the coverage provided by the UVCs sufficient for the verification plan?** No. The SDT covergroups cover what a transaction looks like on one interface (access type, address and data ranges, delay) and the sSDT covergroup covers three data bins. They know nothing about the arbiter: which register configuration was active, which clients requested at the same time, which client won, or the CRC value distribution. DR04-DR09 need information about the configuration and the arbitration.

**Which additional coverpoints are needed?** Register configuration (implemented below). Arbitration scenarios: the set of simultaneously requesting clients (7 non-empty sets) crossed with the priority order and the served client; ties between priorities; transitions static to dynamic and back; priority change while traffic has just finished; MIF ack delay while several clients wait; CRC value bins.

**Register coverage** (`covergroup_marb_reg`): `cp_enable`, `cp_mode` (guard enable == 1), `cp_prio0/1/2` (guard enable == 1 and dynamic mode, bins min, low, mid, high, max) and `cross_enable_mode`. The covergroup is instantiated in the base sequence and sampled once per register configuration after the stimuli (`sample_register_coverage`).

**A3: Basic register coverage** (`covergroup_marb_reg`, report `results/minimal_cov.txt` and `results/prio_sweep_cov.txt`):

| Run | cp_enable | cp_mode | cp_prio0 | cp_prio1 | cp_prio2 | cross | total |
|---|---|---|---|---|---|---|---|
| minimal (static + dynamic 10/200/100) | 50 % | 100 % | 20 % | 20 % | 20 % | 50 % | 43.3 % |
| prio_sweep | 100 % | 100 % | 100 % | 80 % | 80 % | 50 % | 85 % |

**Why sample after the stimuli?** The register model is updated when a register write has finished, and in dynamic mode the DUT needs 6 cycles to sort the priorities. A configuration only counts as covered if it was applied and the traffic under it completed without hanging. Sampling before the stimuli would credit configurations that never ran or that stopped the test, and the coverage would not show what the checkers had a chance to verify.

**What additional testcases are needed?** A test with the arbiter disabled in both modes, one with static mode, and dynamic configurations that visit all priority value ranges for each client. `cl_marb_prio_sweep_test` does this (also all six strict orderings and ties).

**Is it possible to close the cross coverage?** Not completely. `cp_mode` is only sampled when enable == 1, so the two cross bins with enable == 0 (disabled/static, disabled/dynamic) can never be hit. The reachable maximum is 2 of 4 bins (50 %). The cross should be restricted to the enabled case (or the guard on `cp_mode` removed) to make it closable.

## 5 A4 Fully random test

`cl_marb_random_seq` (pyvsc `randobj`) runs a random number of register configurations. Each configuration randomizes enable, mode, the three priorities and the number of transactions per client (`cl_marb_random_cfg`), applies it with the design rules (disable, write priorities, wait for the sort, enable), lets the three clients send random SDT transactions concurrently (`cl_sdt_count_seq`) and samples the register coverage. The amount of stimuli is scaled with `MARB_NUM_CONFIGS` and `MARB_MAX_TRANS`.

**A4 Coverage** (runs of `cl_marb_random_test`; every transaction is compared by the scoreboard and every arbitration by the timing checker, no mismatch and no violation):

| Run | configurations x max transactions | transactions | simulated time | register cov. | SDT fulltrans | SDT delays | CRC data |
|---|---|---|---|---|---|---|---|
| random_small | 2 x 3 | 8 | 490 ns | 43.3 % | 83.3 % | 50 % | 33.3 % |
| random_medium | 10 x 10 | 145 | 1253 ns | 75 % | 100 % | 75 % | 66.7 % |
| random | random 1-10 x 10 | 62 | 638 ns | 51.7 % | 98.6 % | 50 % | 66.7 % |
| random_long | 40 x 20 | 1124 | 19216 ns | 85 % | 100 % | 75 % | 100 % |
| random_large | 60 x 20 | 2046 | 26688 ns | 85 % | 100 % | 75 % | 100 % |

**Which aspects can and should be randomized?** Register configuration (enable, mode, priorities), number of transactions per client, access type, address, data, delay before a request, the MIF ack delay, the overlap of requests between the clients, and the clock period and reset length (already random in the base test). **Not** randomized without control: things the requirements make illegal or undefined: changing the priorities or the mode while enabled (DR06), enabling in dynamic mode before the sort has finished (DR07) and traffic while the arbiter is disabled (it is only completed after enabling, see `cl_marb_pending_test`). They are excluded by the constraint `c_traffic` and by `configure()`, and could be added as negative tests.

**How can timing, sequence items, priorities, and other values be constrained?** With pyvsc: class constraints (`c_enable`, `c_mode`, `c_prio*`, `c_traffic`), `dist` weights (e.g. 10 % each for priority 0 and 255 so the corners are hit, 90 % of enable), `if_then` implications (disabled implies no traffic), `randomize_with` from a test (`num_configs == 50`), soft constraints (default consumer delay) and non-random knobs (`max_trans`). Timing is constrained through the delay fields: the delay before a request (0-15 ns) and the consumer delay (at most 5 cycles). Priorities can be forced equal (`prio0 == prio1`) to hit ties, or restricted to a range to focus on a bin.

**Which coverpoints are hit, which are not, and why?** In the largest run (`random_large`, 2046 transactions): `cp_enable` (disabled 3, enabled 57 configurations), `cp_mode` (static 25, dynamic 32) and `cp_prio0` (100 %, corner bins min 3 and max 1 hits) are exercised. The SDT `cg_fulltrans` cross (100 % of its 18 bins) and the CRC bins data_0 (4 hits) and data_max (9 hits) are hit; the last two need the checksum to be exactly 0 or 255, about 1 in 256 transactions. **Not hit:** (1) `cross_enable_mode` stays at 50 %, the two cross bins with enable == 0 can not be sampled because `cp_mode` is only sampled when enabled. (2) The `min` bins of `cp_prio1` and `cp_prio2` (80 %) are not hit because the random test does not use the priority 0 for CIF1 and CIF2: the DUT drops such a client from its priority list (BUG-1, section 9). (3) The `cg_delays` bins 0 (75 %): bin 0 can never be hit, the observed latency from request to acknowledge is at least one clock cycle, and the MIF agent only reaches [1,5] because the consumer delay is constrained to at most 5 cycles, while the client agents also reach the higher bins when they wait for the other clients.

**What changes when the number of transactions increases?** From 8 to 145 to 2046 transactions the register coverage rises from 43.3 % to 75 % to 85 %, the SDT `cg_fulltrans` from 83.3 % to 100 % to 100 %, and the CRC data coverage from 33.3 % to 66.7 % to 100 %: the rare bins (checksum 0 or 255, priority corner values, the disabled configuration) only fill up with many transactions. The coverage then saturates: 85 % is the reachable maximum of the register covergroup, the rest is unreachable by construction or because of BUG-1. The simulated time grows about linearly with the number of transactions (490 ns, 1253 ns, 26688 ns; the clock period is random per run), and the result depends less on the seed. The default `random_test` (1 to 10 configurations) is a small run, its coverage depends strongly on the seed.

**Which additional tests would be needed to close coverage?** The priority sweep (ties, all orderings), configurations with the arbiter disabled, long MIF delays for the upper delay bins, and tests for the arbitration coverage listed in A3. A restricted cross for the register covergroup.

## 6 A5 SDT and sSDT protocol checkers

`if_sdt_assert_check` (`uvc/sdt/sdt_if_assertions.py`) implements the five SDT protocol requirements PR1-PR5 as five parallel coroutines, in the same style as the provided sSDT checker. It is instantiated for CIF0, CIF1, CIF2 and the MIF; the provided `if_ssdt_assert_check` is instantiated for the CRC interface. Both are started in the environment run phase, and their `passed` flags are asserted in the check phase so that a violation fails the test.

**How does the checker design translate the SDT protocol requirements into assertions?** Each invariant is one coroutine that samples at `RisingEdge(clk)` followed by `ReadOnly()`, so signals are stable and the check is synchronous to the clock. The checks are only active when reset is 0. PR1 (single request): `not (rd == 1 and wr == 1)`. PR2 (address validity): `(rd or wr) -> addr has no X/Z`. PR3 (write data validity): `wr -> wr_data has no X/Z`. PR4 (ack validity): `ack -> (rd or wr)`. PR5 (read data validity): `(ack and rd) -> rd_data has no X/Z`. The implication form is implemented as "evaluate the consequent only when the antecedent holds", so idle values (the producer drives X on addr when idle) do not cause failures. X detection compares each bit of the value string with 0/1. A violation increments a per-requirement counter, prints the time and message and clears `passed`. `cl_marb_sdt_checker_test` forces each violation (PR1-PR4) on CIF1 while the arbiter is disabled and asserts that the right checker reports it. PR5 has no negative test in the simulation, because the SDT monitor would fail on an X read value; the logic of all five checks is also exercised by `tools/sdt_checker_unit_test.py`, which runs without a simulator.

## 7 A6 Reference model and scoreboard

* `cl_marb_seq_item` extends `cl_sdt_seq_item` with an 8 bit `crc` field and its own `__eq__` (access, addr, data and crc), `do_copy` and `__str__`.
* `cl_marb_ref_model` (`uvm_subscriber`) receives the transactions of all three CIF monitors and sends a `cl_marb_seq_item` with the CRC8 (polynomial 0x07, MSB first, over `{addr, data}`) through an analysis port. The function was checked against the CRC-8/SMBUS test vector (`"123456789"` gives `0xF4`) and against the example of the assignment waveform (`{0x01, 0xcb}` gives `0x6a`, `{0xe7, 0xff}` gives `0xdb`).
* `cl_marb_mif_crc_connector` (`uvm_component`) has two `uvm_tlm_analysis_fifo` (MIF and CRC monitors) and an analysis port; it merges one MIF item and one CRC item into a `cl_marb_seq_item`.
* `cl_marb_scb` compares each item of the connector with the next item of the reference model and counts successes and failures; `check_phase` asserts that there are no failures.

The updated diagram with the reference model, the connector and the scoreboard is Fig. 1 (section 1).

**What does the reference model do?** It models the function of the arbiter on transaction level: every transaction accepted by a CIF is forwarded unchanged to the MIF with its CRC8. The comparison with the MIF-CRC transaction therefore checks that the address, write data and read data reach the right place and that the CRC is correct.

**What does the reference model not do?** It has no timing and does not model the arbitration: which client is served first, the priorities, the registers and the enable bit, the ack timing, the CRC valid timing. The monitors report a transaction only after the ack, when the arbitration has already happened, so TLM comparison can not check it. It relies on DR08 (one transaction at a time) for the ordering. Arbitration and timing are checked by the timing checker (A7).

## 8 A7 Memory Arbiter timing checker

`cl_marb_timing_checker` observes the three CIF interfaces, the MIF and the CRC interface on pin level and gets the register model in the environment connect phase (the same way the virtual sequencer gets it). It samples every clock cycle at `RisingEdge + ReadOnly`, outside reset.

| ID | Requirement | Assertion |
|---|---|---|
| ARB1 | DR09, DR04, DR05 | The acknowledged CIF is the highest priority one among the clients requesting when the arbiter selected (the cycle before the MIF request starts). Static: CIF0, CIF1, CIF2. Dynamic: highest priority value first, ties by index |
| ARB2 | DR08 | At most one CIF ack per cycle; implemented in the separate component `cl_marb_multi_ack_checker` (A8.2) |
| ARB3 | DR10 | A CIF ack only together with the MIF ack and only for a requesting client; every MIF ack closes with exactly one CIF ack |
| ARB4 | DR03 | At the ack, MIF rd, wr, addr (and wr_data for writes) equal those of the acknowledged CIF |
| ARB5 | DR06 | No MIF access while the register model says disabled |
| ARB6 | | No MIF access when no client requested |
| ARB7 | DR13 | CRC valid equals the MIF ack in every cycle |
| ARB8 | DR15 | A request is not aborted: rd, wr and addr of a CIF stay unchanged until the acknowledge |

**How does the checker design translate the Memory Arbiter requirements into assertions?** The arbiter selects a client at the clock edge where it leaves idle, from the requests and priority list of the cycle before. The checker therefore remembers the request vector of the previous cycle, detects the start of a MIF transaction (rd or wr rising) and computes the expected winner from that vector and the priority order derived from the register model (mode, priorities). At the MIF ack it compares the expected winner with the acknowledged CIF. The register model is updated when a register write completes and the DUT needs time to apply a change, so ARB1 is only evaluated when the configuration has been stable for `CTRL_SETTLE_CYCLES` (3) cycles, and in dynamic mode for `dprio_reg_write_delay + 2` cycles after a priority write. ARB5 is deferred by 6 cycles so that a late register model update does not give a false failure. The number of checked and unchecked arbitrations is reported in the check phase.

**Validation of the checker.** `tools/timing_checker_model_test.py` runs the checker against a cycle based Python port of the arbiter FSM and priority logic: 40 of 40 random runs pass (1065 arbitrations checked in the last run), an arbiter with reversed priorities is detected in 20 of 20 runs, and clients that withdraw requests (DR15) are detected by ARB8 in 20 of 20 runs. This validates the checker logic and the timing assumptions against the RTL, not the RTL itself. The simulation of the mutated RTL of section 10 (A8.3) verifies each assertion against the real RTL. Further checks that need no simulator: `tools/pyvsc_unit_check.py` runs the covergroups (including the `iff` guards), constraints, sequence items and the reference model with the real pyvsc/pyuvm libraries,.

## 9 Results

Environment: the course container (Ubuntu 24.04, Icarus Verilog 12.0, Python 3.12.3) with the pinned packages cocotb 2.0.0, pyuvm 4.0.1, pyvsc 0.8.8 and PyBoolector. `bash run_all.sh` ran 21 simulations: all 19 functional runs passed (4275 transactions compared by the scoreboard, no mismatch, no checker violation) and the two BUG-1 demos failed as intended. In addition 9 runs on mutated RTL or with a faulty reference model (section 10, A8.3) were all detected by the checkers. The same functional tests gave the same pass/fail results when they were also run natively with Icarus 13.0 and pyvsc 1.1.0. The versions and the seed of each run are stored in `results/versions.txt` and `results/summary.txt`. The merged coverage is in `results/merged_report.txt`.

| Test (run name) | Purpose | Result | Transactions compared | Arbitrations checked |
|---|---|---|---|---|
| cl_marb_minimal_test (minimal) | A2: read/write, static and dynamic | PASS | 10 | 10 |
| cl_marb_prio_sweep_test (prio_sweep) | all priority orderings, ties, value ranges | PASS | 57 | 57 |
| cl_marb_pending_test (pending) | requests pending while disabled complete after enabling (DR15, DR06) | PASS | 6 | 4 (+2 not checked) |
| cl_marb_random_test (random) | A4 default | PASS | 62 | 62 |
| cl_marb_random_long_test (random_long) | A4, 40 configurations | PASS | 1124 | 1124 |
| cl_marb_random_test (random_small) | A4, 2 configurations | PASS | 8 | 8 |
| cl_marb_random_test (random_medium) | A4, 10 configurations | PASS | 145 | 145 |
| cl_marb_random_test (random_large) | A4, 60 configurations | PASS | 2046 | 2046 |
| neg_test (cl_marb_neg_test) | negative test: aborted request (ARB8) and sSDT PR3 | PASS | - | - |
| sdt_checker (cl_marb_sdt_checker_test) | negative test of the SDT checkers: 21 violations of PR1-PR4 forced, all detected | PASS | - | - |
| 9 x cl_marb_random_test | A8: ADDR_WIDTH in {4, 8, 12} x DATA_WIDTH in {4, 8, 16} | all PASS | 817 | all |
| cl_marb_dyn_default_prio_demo (dyn_default_prio) | BUG-1: dynamic mode without a priority write | FAIL (expected) | - | - |
| cl_marb_zero_prio_demo (zero_prio_demo) | BUG-1: client with the priority 0 | FAIL (expected) | - | - |

**Finding BUG-1: a client with the dynamic priority 0 is dropped from the priority list (RTL bug).** The priority is an 8 bit value from 0 to 255 and 0 is the default (DR09), so 0 is a legal value. In `single_sort.sv` a value is only inserted into the sorted list when `new_val > current_val`, and the sorters are cleared to the value 0 and client 0. A client with the priority 0 is therefore never inserted, and its list position keeps the cleared entry "client 0". For the priorities (CIF0, CIF1, CIF2) = (0, 40, 0) the DUT list is [CIF1, CIF0, CIF0] and CIF2 never appears. The arbiter then selects CIF0 when only CIF2 requests: CIF0 does not request, so the MIF shows the address X and CIF2 is never served. A Python port of the sorter shows that exactly the priority tuples with a zero fail, 45 of 125 tested tuples, and all tuples without a zero sort correctly (ties included). The only zero that is harmless is the priority of CIF0 when it is the lowest, because its list position is the cleared value. Two special cases follow: dynamic mode after reset without a write to the priority register (all priorities 0, list [CIF0, CIF0, CIF0]) and all-zero priorities in general, which violates DR09 (equal priorities shall be served CIF1, CIF2, CIF3).

*Evidence from the simulation:* `cl_marb_zero_prio_demo` and `cl_marb_dyn_default_prio_demo` fail with a violation of SDT PR2 on the MIF (`addr was XXXXXXXX while rd/wr was asserted`). In the first version of the random test (priority 0 allowed for all clients) the failing runs showed the same, together with an ARB1 violation of the timing checker (CIF2 should be served, CIF0 was acknowledged). The regression tests therefore avoid the priority 0 for CIF1 and CIF2 (`allow_zero_prio`, `MARB_ALLOW_ZERO_PRIO=1` includes them); as a result the `min` bins of `cp_prio1` and `cp_prio2` can only be hit by the demo tests, which is a justified coverage exclusion.

## 10 A8 Additional tasks

1. **Coverage closure.** After A4 the missing bins were the rare corner values of the CRC (data 0 and 0xFF), the disabled configuration and the priority corners (small runs), the width bins of the parameter coverage, and the bins listed in section 5. `cl_marb_prio_sweep_test` closes the register bins and all priority orderings and ties (all of `cp_prio0`, 80 % of `cp_prio1/2`); the large random run closes the SDT cross and the CRC bins; the width runs close the parameter coverage. **A8: Closed Coverage** (merge of the 20 coverage databases, `results/merged_report.txt`): parameter 100 %, SDT `cg_fulltrans` 100 %, sSDT `cg_ssdt` 100 %, register covergroup 85 %, SDT `cg_delays` 75 %. The remaining bins are not closable: `cross_enable_mode` for enable == 0 (the guard of `cp_mode`, section 4), the `min` bins of `cp_prio1/2` (RTL BUG-1, only reachable by the failing demo tests) and `cg_delays` bin 0 (latency of at least one cycle). They would be excluded in a coverage review, with this justification.
2. **Multiple ACK checker.** `cl_marb_multi_ack_checker` is a separate checker component (`cl_marb_multi_ack_checker.py`), created in the environment and started in its run phase. It samples the ack signals of the three CIFs every clock cycle and checks that at most one CIF is acknowledged (assertion ARB2, DR08); its result is asserted in the check phase of the environment.
3. **Test the checkers.** The checkers are verified with inverse tests (table below the list): mutated copies of the RTL with one deliberate bug each (`tools/make_mutants.py`, run with `make <test> RTL_VERSION=rtl_mut_<name>`), a fault injected into the reference model, and negative tests which force protocol violations. Each checker passes the correct RTL (no violation in any functional run) and fails its mutant. **Are all assertions exercised?** All arbitration assertions (ARB1-ARB8), the scoreboard and the SDT checks PR1-PR4 are; the table also lists the few which are not, with the reason. The Python model `tools/timing_checker_model_test.py` was a first validation of the timing checker before the simulation.
4. **Parametrization.** The base test reads `ADDR_WIDTH` and `DATA_WIDTH` from the DUT (`cocotb.top`) and sets the widths in the configuration; the SDT coverage bins, the reference model and the connector use them. The random test passes for all nine combinations of ADDR_WIDTH in {4, 8, 12} and DATA_WIDTH in {4, 8, 16} (`make ADDR_WIDTH=<a> DATA_WIDTH=<d> cl_marb_random_test`).
5. **Parameter coverage.** `covergroup_marb_param` (address and data width bins small, default, large, and their cross) is 25.9 % in a single run and **100 %** after merging the nine width runs.

**Checker verification (A8.3).** Every row is a separate simulation in the course environment (`results/mut_*.log`, `results/ref_fault.log`). A checker passes the correct RTL (zero violations in all functional runs) and fails the RTL with its bug. Other checks may also fire in the same run (e.g. an inverted write data also gives scoreboard mismatches), the table shows the aimed checker.

| Assertion | Exercised by | Test | Result |
|---|---|---|---|
| ARB1 priority order (DR09) | mutant mut_arb1: static priority order reversed | cl_marb_prio_sweep_test | detected, 4 reports |
| ARB2 single acknowledge (DR08, `cl_marb_multi_ack_checker`) | mutant mut_arb2: all CIFs acknowledged | cl_marb_prio_sweep_test | detected, 19 reports |
| ARB3 handshake (DR10) | mutant mut_arb3: CIF ack without waiting for the MIF ack | cl_marb_prio_sweep_test | detected, 114 reports |
| ARB4 MIF shows the served CIF (DR03) | mutant mut_arb4: inverted MIF write data | cl_marb_prio_sweep_test | detected, 57 reports |
| ARB5 no access while disabled (DR06) | mutant mut_arb5: enable bit ignored | cl_marb_pending_test | detected, 1 reports |
| ARB6 no access without request | mutant mut_arb6: access without any request | cl_marb_minimal_test | detected, 1 reports |
| ARB7 CRC valid with MIF ack (DR13) | mutant mut_arb7: CRC valid only for reads | cl_marb_minimal_test | detected, 8 reports |
| Scoreboard, CRC8 (DR14), DUT side | mutant mut_crc: CRC polynomial 0x09 instead of 0x07 | cl_marb_minimal_test | detected, 10 reports |
| Scoreboard, reference model side | fault injected into the reference model (`MARB_INJECT_REF_FAULT=1`) | cl_marb_minimal_test | detected, 10 reports |
| ARB8 request not aborted (DR15) | CIF2 request withdrawn by the test | cl_marb_neg_test | detected, test passes |
| SDT PR1-PR4 (`if_sdt_assert_check`) | violations forced on CIF1 | cl_marb_sdt_checker_test | detected, 21 reports |
| sSDT PR3 (provided checker) | `crc_data` forced to a non-zero value while valid is low | cl_marb_neg_test | detected, test passes |
| **Not exercised:** SDT PR5, sSDT PR1 and PR2, APB checker | PR5 and sSDT PR2 need an X value in a monitored signal, the SDT/sSDT monitors convert it with `int()` and the test would crash in the UVC; sSDT PR1 is checked in reset where the provided checker is stopped; the APB checker is provided | - | known gap |

## 11 Check against the course guidelines

The guidelines of the lectures were collected from the slides and compared with the testbench:

| Guideline (lecture) | In this assignment |
|---|---|
| Stimulus, coverage and checkers are independent of each other (LE05, LE12) | Random sequences know nothing about coverage; checkers only observe pins or transactions; coverage is sampled separately from the register model. |
| Random data is constrained to hit interesting cases (LE05, LE10) | `dist` weights for the priority corner values, `if_then` implications, soft limits, knobs (`MARB_NUM_CONFIGS`, `MARB_MAX_TRANS`). |
| Results are reproducible: store versions, configuration and seed (LE10, LE14) | `results/versions.txt` has the versions, `results/summary.txt` the seed of every run; `COCOTB_RANDOM_SEED=<seed>` repeats a run and `SEED=<seed> bash run_all.sh` seeds all runs. |
| Verification environment is independent of the test; tests only select sequences (LE05, LE08) | Tests override the base virtual sequence through the factory (`start_of_simulation_phase`); the environment is shared by all tests. |
| ConfigDB only for sharing configuration objects; parameters stored in the configuration class (LE15) | One configuration object per UVC in `cl_marb_tb_config`, nothing else in the ConfigDB; the DUT widths are read once and stored with `set_widths`. |
| No sequence refers directly to a UVC sequencer, use the virtual sequencer; the UVC sequence library stays generic (LE08, LE09) | The virtual sequences use the handles of the virtual sequencer; DUT specific sequences are in the testbench, the UVC sequences are reused. |
| Reference model: function only, no timing; scoreboard architecturally separate (LE12, LE13) | `cl_marb_ref_model` only computes the CRC8, `cl_marb_scb` compares; the arbitration is checked by pin level checkers. |
| Always do inverse testing: invalidate the RTL or the reference model and check that the scoreboard fails (LE15) | `mut_crc`, `mut_arb4` and `ref_fault` (section 10). |
| Validate the coverage with known data; sample at the right time; guard the coverpoints (LE11) | `tools/pyvsc_unit_check.py` (known samples, guards, cross); sampling after the stimuli of each configuration; `iff` guards of the assignment. |
| Handle unhit bins: better stimulus first, exclusions only as last resort and justified (LE11, LE14, LE15) | Sections 4, 5 and 10: each unclosed bin is analysed (guard of the cross, BUG-1, latency of at least one cycle). |
| Verification plan in the sVP format, mapping requirements to coverage and checkers (LE14) | `marb_svp.csv`: 28 entries with the columns of the template; every checker and covergroup named exists in the testbench. |
| Hand-in: PDF max 15 pages, one section per task, who did what, code runs in Docker, coverage reports, plan (LE16, LE17) | The report is organised by task; the code, the results and the plan are in the package built by `prepare_submission.py`; all simulations were run in the course container. |

## 12 Tricky and special code

* **Sampling alignment in the timing checker** (`cl_marb_timing_checker.py`). The testbench drives its signals right after the clock edge, so at `RisingEdge + ReadOnly` the values of the cycle before are exactly what the DUT sampled at the edge. The arbiter's selection is therefore compared with the request vector of the previous sample, not the current one.
* **Settle guards.** The register model is updated when an APB write returns, the DUT applies it a few cycles earlier or later, and the priority sort takes `dprio_reg_write_delay` cycles. ARB1 is only evaluated when the configuration has been stable for long enough, and ARB5 is deferred, so valid register transitions never give false failures. Unchecked arbitrations are counted and reported.
* **Design-rule-aware stimulus** (`cl_marb_tb_base_seq.configure`): disable in the current mode, change the mode only while disabled, write the priorities, wait for the sort, enable, then read the registers back. In dynamic mode the priorities are always written, because the DUT only starts sorting on a write.
* **Coverage guards** (`cl_marb_coverage.py`): `cp_mode` is guarded by `enable == 1`; the priority coverpoints by an extra sample argument `dyn_en`, derived in a wrapper so the sampling call keeps the signature required by the assignment. The reachable maximum of the cross is explained in section 4.
* **Scalable random test** (`cl_marb_random_seq.py`): the number of configurations is a *soft* constraint, so `randomize_with` from a test can ask for more; the transaction limit is a non-random `vsc.uint8_t` knob that is changed before randomizing.
* **Width independence:** the testbench reads `ADDR_WIDTH` and `DATA_WIDTH` from the DUT; the SDT covergroup bins, reference model and connector use them.

## 13 Known limitations

Reset in the middle of traffic, changing the mode or the priorities while enabled and enabling in dynamic mode before the sort has finished are not stimulated. There is no simulation test for PR5 of the SDT protocol. The CRC width is fixed to 8 bit. The SDT checker PR5, the sSDT checks PR1 and PR2 and the provided APB checker have no negative test (see the table of section 10).

## 14 Use of generative AI

[State where, how and when AI tools were used, as required by the DTU rules for the course.]
