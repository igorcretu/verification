# Presentation (7 Dec, about 10 minutes + questions on the course material)

Everyone in the group should be able to answer for any part. Use the real results from `results/summary.txt`, the merged coverage and 2-3 waveforms.

## 10 minute plan (8 slides)

| Min | Slide | Say / show |
|---|---|---|
| 0:00-1:00 | **DUT and goal** | Memory arbiter: 3 clients (SDT), MIF (SDT), CRC (sSDT), APB registers (enable, mode, dynamic priority). Goal: PyUVM testbench with plan, coverage, random tests and checkers. |
| 1:00-2:30 | **Verification strategy + plan (A1)** | Requirement -> coverage + checker mapping (`marb_svp.csv`, 28 entries). Priority = what a violation does to the system: arbitration, data path, protocols are High. |
| 2:30-4:00 | **Testbench architecture (A2, A6)** | Diagram: 3 producer agents, MIF consumer agent, passive CRC agent, APB via virtual sequencer, ref model + MIF-CRC connector + scoreboard. Why the CRC agent is passive. |
| 4:00-5:00 | **Stimulus (A4)** | `configure()` follows DR06/DR07, random sequence with pyvsc constraints (dist, implication, soft limit), knobs `MARB_NUM_CONFIGS`/`MARB_MAX_TRANS`. |
| 5:00-6:30 | **Checking (A5, A6, A7)** | Three levels: protocol assertions (SDT PR1-5), TLM ref model + scoreboard (CRC8), pin level timing checker ARB1-8. Why arbitration can not be checked at TLM level (monitor reports after the ack). |
| 6:30-8:00 | **Results + coverage** | Regression table, merged coverage, what is not closable (enable==0 cross) and why. Effect of more transactions (A4). |
| 8:00-9:00 | **Finding BUG-1** | A client with dynamic priority 0 is dropped from the priority list (`single_sort.sv` inserts only if `new_val > current_val`, sorters are cleared to 0). The arbiter selects an idle client, MIF address is X, the request is never served. Show `cl_marb_zero_prio_demo` (PR2 violation) and the Python sorter port (exactly the tuples with a zero fail). Also explain why the regression avoids priority 0 and which coverage bins this excludes. |
| 9:00-10:00 | **Limitations + wrap-up** | No reset-during-traffic test; SDT PR5, sSDT PR1/PR2 and the provided APB checker have no negative test. What would be next. |

## Questions to be ready for

**Methodology**
* *Why constrained random instead of directed tests?* Larger state space is covered with less effort; constraints keep legal; coverage tells when done; seeds are reproducible. Directed tests are still needed for corner cases (priority sweep, pending requests).
* *Stimulus, coverage, checkers: why separate?* They must be independent ("perpendicular"): stimulus is the input, coverage shows what was visited, checkers decide correct/incorrect. A coverage hit without a passing checker means nothing.
* *When are we done?* All coverage bins hit or justified (unreachable/excluded), all checkers active and passing, results reproducible with the seed.
* *What is functional vs code coverage?* Functional covers the requirements (what we chose to observe); code coverage (line/toggle) is structural and found automatically.
* *Why guard coverage?* So only valid scenarios count, e.g. priorities only counted when enabled in dynamic mode; no false positive coverage on a failing check.

**PyUVM / cocotb**
* *UVM phases?* build (top-down, create components), connect (TLM), run (time consuming, objections), check/report. Objections keep the run phase alive.
* *ConfigDB vs factory?* ConfigDB shares configuration objects with components by hierarchical path; the factory creates objects and allows type overrides (used for the sequence item widths and for replacing the base sequence in a test).
* *Why a virtual sequencer?* Coordinates sequences on several agents (register writes + client traffic) from one place.
* *Driver vs monitor vs sequencer?* Sequencer arbitrates items, driver converts items to pins, monitor converts pins to transactions.
* *What is `ReadOnly` for?* Sampling after all delta cycles of the time step, so signals are stable. cocotb coroutines run in the simulator time step order (race conditions, see E03).
* *TLM analysis port vs port/export vs FIFO?* Analysis port broadcasts one-to-many (write); FIFO decouples producer and consumer in time (used in the scoreboard).

**Checkers**
* *Reference model vs scoreboard?* Model computes the expected result, scoreboard compares; separated for maintenance and reuse.
* *Why can the arbitration not be checked by the scoreboard?* TLM abstracts time and the monitor reports after the ack; arbitration needs pin level timing -> assertion style checker with the register model.
* *No SVA in cocotb: how did you do assertions?* Coroutines sampling at `RisingEdge` + `ReadOnly`, reporting through a `passed` flag asserted in check/report phase.
* *How do you know the checkers themselves are right?* Inverse tests as the lectures recommend: mutated RTL, one bug per checker (ARB1-ARB7 and a wrong CRC polynomial), a faulty reference model for the scoreboard, forced protocol violations; every checker passes the correct RTL and fails its mutant. Ref model also checked against the CRC-8/SMBUS test vector.

**Design**
* *What does the CRC cover?* `{addr, data}`, polynomial 0x07, MSB first; `0x6a` for `{0x01, 0xcb}` as in the assignment waveform.
* *Why must the arbiter be disabled for priority changes?* The sort needs `n` clients cycles (6 in the TB with margin) and the priority list is only updated when the sorter is idle.
* *Static vs dynamic priority?* Static fixed CIF0 > CIF1 > CIF2; dynamic by the register values (higher value first, ties in index order).

## Before the presentation
* Rerun `bash run_all.sh`, check that `results/summary.txt` matches the report.
* Have the waveform viewer open (static and dynamic arbitration order) and the coverage viewer (`pyucis-viewer results/merged_cov.xml`).
* Agree who presents which slide. Mark who did what in the report.
