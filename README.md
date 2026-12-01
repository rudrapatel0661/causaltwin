# CausalTwin: Fix the cause, not the symptom

**SNH'26 (SpectoV National Hackathon) · AI track · Challenge SNH-AI-01**

Most factory AI says *"high chance of failure."* CausalTwin aims to say *"Lower oven temperature by 5% and failure risk drops sharply. Turning down the exhaust fan does nothing."*

It is a **causal digital twin**: it learns cause-and-effect links from sensor and event data, simulates what-if interventions, and recommends the smallest change that prevents a failure, with a confidence score.

> **Status: Day 2 of 6.** The simulator, data loader and causal discovery engine are done. The what-if engine, recommender and dashboard are in progress.

## Who it is for
Maintenance engineers, process engineers and shift supervisors in small and mid-sized food factories. Plant owners also gain, through less downtime and fewer wasted batches.

## The demo plant (simulated)
A 7-day, minute-by-minute simulation of a biscuit line with 11 sensors, an event log, and three built-in failures:

| Scenario | What happens | Correct fix |
|---|---|---|
| Heater drift (day 2) | Oven controller drifts hot, so batches burn | Lower oven temperature |
| Dry air (day 3) | Very dry air dries the dough, so the core over-bakes | Lower oven temperature or speed up the conveyor |
| Bearing wear (days 4–6) | A worn bearing makes the motor shake and trip | Maintenance (no single setting is enough) |

The **decoy**: exhaust fan speed rises automatically with oven temperature, so it correlates with failures but doesn't cause them.

All data is **simulated** by `sim/factory.py`. Because we wrote the simulator, we know the true causes and can measure whether CausalTwin finds them.

![Week overview](docs/week_overview.png)

## How it finds causes
`discovery/pcmci_lite.py` is our own simplified implementation of the PCMCI idea (Runge et al., 2019):
1. **Partial correlation test:** do X and Y still move together after removing everything other variables explain? If not, there is no direct link.
2. **PC1 step:** for each variable, keep only lagged candidates that stay linked as more conditions are added.
3. **MCI step:** test each link again while conditioning on the parents of *both* ends. This removes false links caused by variables simply remembering their own past.
4. **FDR correction:** Benjamini-Hochberg, so thousands of tests don't create false alarms by chance.

### Results (computed, not hand-entered)
On the 7-day simulated week (seed 42), CausalTwin recovered **13/13 true causal links with 0 false links**, correct delays and correct directions, in about 1.5 s. Exhaust fan speed (the decoy) was **not** linked to failure.

![Discovered graph](docs/discovered_graph.png)

On 10 fresh simulator seeds (`python -m scripts.run_discovery --benchmark`): **mean precision 0.993, mean recall 0.977, decoy wrongly blamed in 0/10 runs.** The occasional miss is a weak failure link. Failure is a rare 0/1 event, which a linear test detects less reliably. On short windows (12–48 h) accuracy drops, which the confidence layer will report.

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m sim.factory --days 7 --seed 42 --out data   # generate the plant data
python -m ingest.loader                               # load + validate it
python -m scripts.plot_week                           # docs/week_overview.png
python -m scripts.run_discovery --benchmark           # discover graph + score vs truth
pytest                                                # run tests
```

## Project structure
```
sim/factory.py       ground-truth plant simulator + true what-if rollouts
ingest/loader.py     sensors + event log -> clean regular table (works for real CSVs too)
discovery/pcmci_lite.py  time-lagged causal discovery (our PCMCI-style implementation)
eval/metrics.py      precision / recall / SHD / lag + sign accuracy vs. the true graph
scripts/plot_week.py overview chart
scripts/run_discovery.py run discovery, score it, draw the graph, benchmark seeds
tests/               unit tests
```

## Disclosure
See [DISCLOSURE.md](DISCLOSURE.md).
