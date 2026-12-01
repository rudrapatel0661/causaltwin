# CausalTwin: Fix the cause, not the symptom

**SNH'26 (SpectoV National Hackathon) · AI track · Challenge SNH-AI-01**

Most factory AI says *"high chance of failure."* CausalTwin aims to say *"Lower oven temperature by 5% and failure risk drops sharply. Turning down the exhaust fan does nothing."*

It is a **causal digital twin**: it learns cause-and-effect links from sensor and event data, simulates what-if interventions, and recommends the smallest change that prevents a failure, with a confidence score.

> **Status: Day 1 of 6.** The simulator and data loader are done. Discovery, the what-if engine, the recommender and the dashboard are in progress.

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

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m sim.factory --days 7 --seed 42 --out data   # generate the plant data
python -m ingest.loader                               # load + validate it
python -m scripts.plot_week                           # docs/week_overview.png
pytest                                                # run tests
```

## Project structure
```
sim/factory.py       ground-truth plant simulator + true what-if rollouts
ingest/loader.py     sensors + event log -> clean regular table (works for real CSVs too)
scripts/plot_week.py overview chart
tests/               unit tests
```

## Disclosure
See [DISCLOSURE.md](DISCLOSURE.md).
