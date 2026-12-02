# CausalTwin: Fix the cause, not the symptom

**SNH'26 (SpectoV National Hackathon) · AI track · Challenge SNH-AI-01**

**Live demo: https://causaltwin-snh26.streamlit.app/**

Most factory AI says *"high chance of failure."* CausalTwin aims to say *"Lower oven temperature by 5% and failure risk drops sharply. Turning down the exhaust fan does nothing."*

It is a **causal digital twin**: it learns cause-and-effect links from sensor and event data, simulates what-if interventions, and recommends the smallest change that prevents a failure, with a confidence score.

> **Status: complete.** Causal discovery, dynamic graph, what-if simulator, smallest-fix recommender, confidence layer and the interactive dashboard are built, tested (43 tests) and evaluated against ground truth.

## Architecture
```mermaid
flowchart LR
  A["Sensors + event log (CSV)"] --> B["ingest/loader: clean, align, encode events"]
  B --> C["discovery/pcmci_lite: causal graph"]
  C --> D["discovery/rolling: dynamic graph"]
  C --> E["scm/model: one equation per variable + hidden-fault detector"]
  E --> F["scm/whatif: do-interventions, Monte Carlo futures"]
  F --> G["recommend/search: smallest fix or maintenance call"]
  G --> H["explain: confidence checks + plain English"]
  D --> I["app: Streamlit dashboard"]
  H --> I
  S["sim/factory: simulated plant with known true causes"] -. "scores" .-> C
  S -. "scores" .-> F
  S -. "verifies fixes" .-> G
```

## Try the dashboard
```bash
streamlit run app/streamlit_app.py
```
The twin **learns from last week** (simulated 1–7 Nov), then watches **this week** (8–14 Nov), data it has never seen, as if live. Pick a moment (normal running, heater fault, dry air, bearing wear, or any minute).

The page opens like a product site: a navigation bar with a live status light, a landing section with four proof points computed by the evaluation scripts (causes found, what-if error vs ordinary ML, direction accuracy, decoy test), and then a **live mimic of biscuit line 1**, like a plant control-room screen: mixer, conveyor with biscuits moving, tunnel oven with its exhaust fan, motor, power feed and the QC station. Every sensor has a tag plate with its live value, and the twin's answer is drawn on the machines: the cause path in red, an unmeasured cause in yellow, the decoy with a prohibition sign, the fix as a blue "change −8%" tag, and biscuits leaving the oven burnt in proportion to the predicted failure rate.

Below it, the page answers **"Why is it failing?"** with a cause chain traced back from failure along the learned map. For example: unmeasured fault → oven temp 193 °C → core temp 100 °C → failure 35%, with the exhaust fan marked by a prohibition sign as **not a cause** and the smallest fix underneath as a blue mandatory-action sign. The look is factory safety signage, and colour follows the ISO 7010 meanings every plant worker already knows: **red = stop / failure, yellow = caution / unmeasured cause, blue = mandatory action (the fix), green = safe**. Hazard stripes appear only while the line is failing. Plates have an enamel-sign gloss, the failure rate is shown as a glass tank of liquid with a moving surface, red cause lines flow toward the failure, and sections rise in on load. All motion stops when the viewer's system asks for reduced motion.

| Tab | What you see |
|---|---|
| Live line | Sensors, event log, failures, hidden-cause alerts, 30-minute risk forecast |
| Cause map | The learned cause-and-effect map drawn as sign plates, with delays and stability; replay how it changed over the week |
| What-if | Sliders for oven, conveyor, mixer and fan: CausalTwin's prediction vs ordinary ML (vs the true answer, if revealed) |
| Fix | Smallest fix in plain English, risk-vs-change curves, confidence checks on demand, verification in the simulator |
| Evidence | Every accuracy number and chart from the evaluation scripts |

**"Show the simulator's true answers"** in the sidebar shows the true answer next to every prediction. That's only possible because the plant is simulated, and it's how you can check the twin yourself.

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

## Dynamic causal graph
`discovery/rolling.py` re-learns the graph every 4 hours from the previous 48 hours. As the conveyor bearing wears (days 4–6), the **vibration → failure** link appears and strengthens, while **core temperature → failure** fades once the heat-related faults are over. Fan → failure was found in **0 of 31** windows. Mean per-window precision is 0.94 and recall 0.92.

![Dynamic graph](docs/dynamic_graph.png)

## What-if simulator
`scm/model.py` learns one equation per variable, using **only its discovered causes**. `scm/whatif.py` then answers *"what happens to failure risk if we do X now?"*:
- **Intervention, not observation:** do(X: −6%) holds X 6% below its natural value. This cuts X off from its usual causes and pushes the change down every arrow leaving X.
- **Monte Carlo:** 300 simulated futures, 30 minutes ahead, with and without the change (same random noise in both), giving the predicted change in risk and an 80% range.
- **Hidden-fault detector:** if a variable has run significantly above its equation for the last hour (|z| > 3), the twin flags an unseen cause and assumes it persists. It flagged the hidden heater fault at every test point during that scenario, and never during normal running.
- **Failure model chosen on held-out data:** noisy-OR (each cause is its own failure mechanism), logistic, or boosted trees, all forced to respect the graph's signs. Blocked cross-validation picked noisy-OR.

### Accuracy on an unseen week
We trained on week seed 42, then tested on **a different week (seed 7)**. For 72 interventions at 12 moments, CausalTwin's predicted change in failure risk was compared with the simulator's **true** answer (`python -m scripts.eval_whatif`):

| Scenario | Mean abs. error | Direction correct |
|---|---|---|
| Normal running | 0.4 pp | 100% |
| Heater drift | 2.8 pp | 100% |
| Dry air | 3.7 pp | 100% |
| Bearing wear | 2.5 pp | 100% |
| **Overall** | **2.4 pp** | **100%** |

Fan changes are always predicted to do exactly nothing, which is correct.

![What-if accuracy](docs/whatif_accuracy.png)

**Known limitations (honest):**
- During bearing wear, the benefit of slowing the conveyor is under-estimated (−6 to −11 pp predicted vs. −16 to −20 pp true).
- Predicted changes are slightly too small in general.
- The 80% range in the what-if reflects only random variation in the future. Model uncertainty is covered separately by the confidence layer below.

## Recommending the smallest fix
`recommend/search.py` tries each controllable setting in both directions, 1% at a time up to its safe limit, and picks the reachable option with the **least effort** (change ÷ safe range). If no single setting reaches the target, it tries **pairs**. If nothing within safe limits is enough, it says so and **diagnoses why**: which direct cause of failure is abnormal, and whether *its* known causes explain it. If they don't, the problem is outside the settings, so it calls for maintenance.

**Verified in the simulator** (unseen week; each recommended action was applied in the simulator to get the true result):

| Moment | CausalTwin says | Predicted after | **True after** |
|---|---|---|---|
| Normal running | No action needed | — | — |
| Heater fault | Lower oven 8% (hidden heater fault detected) | 4.1% | **3.6%** (was 36%) |
| Dry air | Lower oven 5% | 4.3% | **4.4%** (was 33%) |
| Worn bearing | Not fixable by settings → **maintenance**; stop-gap: oven −10% + conveyor −15% | 6.7% | **8.6%** (was 38%) |

Full sample explanations: [docs/sample_explanations.md](docs/sample_explanations.md).

## How much to trust it: the confidence layer
`explain/confidence.py` grades every recommendation High / Medium / Low with three independent checks:
1. **Edge stability:** discovery is re-run on 20 block-bootstrap "alternative histories" made of real 4-hour blocks. It never compares values across a join between blocks; an early version did, and the joins created a fake fan → core temperature link. The recommendation is only as stable as the **weakest link on its causal path**.
2. **Effect range:** the equations are refitted on each alternative history, and the what-if is repeated.
3. **Placebo test:** the recommended setting's timeline is shifted by a random day-plus offset, which breaks its real timing, and everything is re-learned. A trustworthy pipeline must then report about zero effect. All tested recommendations passed (placebo effect 0.0 pp).

All 11 true links not involving failure were found in **100%** of resamples. Links into *failure* are less stable: core temp → failure 75%, vibration → failure 90%, because failures are rare 0/1 events. So oven recommendations are honestly graded **Medium**, and the explanation says why.

## CausalTwin vs ordinary ML
A typical predictive-maintenance model (gradient-boosted trees on all sensors) is good at *predicting* failures. Used for decisions, though, it misleads (`eval/baseline.py`, `python -m scripts.eval_recommender`):

| On 72 interventions, unseen week | CausalTwin | Ordinary ML "change one input" |
|---|---|---|
| Mean abs. error vs truth | **2.4 pp** | 13.8 pp |
| Direction correct | **100%** | 27% |
| Effect claimed for the decoy fan | **0 pp** | up to 7.2 pp |

During the heater fault, the true effect of lowering the oven 6% is −32 pp. CausalTwin predicts −30 pp; ordinary ML predicts **+4 pp**, the wrong direction, because it holds core temperature frozen. In the correlation ranking, the decoy fan comes out level with the oven and above core temperature, the real direct cause of burnt batches.

![Baseline vs causal](docs/baseline_vs_causal.png)

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m sim.factory --days 7 --seed 42 --out data   # generate the plant data
python -m ingest.loader                               # load + validate it
python -m scripts.plot_week                           # docs/week_overview.png
python -m scripts.run_discovery --benchmark           # discover graph + score vs truth
python -m scripts.eval_whatif                         # what-if accuracy + dynamic graph
python -m scripts.eval_recommender                    # recommender, confidence, ML baseline (~1-3 min)
pytest                                                # run tests
```

## Deploy
- **Streamlit Community Cloud:** New app → this repo → main file `app/streamlit_app.py` → Advanced settings: Python 3.11. The app learns the twin at start-up (about 10 s) and reads precomputed stability and rolling-graph results from `docs/*.csv`.
- **Docker:** `docker build -t causaltwin .` then `docker run -p 8501:8501 causaltwin`.

## Project structure
```
sim/factory.py       ground-truth plant simulator + true what-if rollouts
ingest/loader.py     sensors + event log -> clean regular table (works for real CSVs too)
discovery/pcmci_lite.py  time-lagged causal discovery (our PCMCI-style implementation)
discovery/rolling.py dynamic graph: re-learn on a sliding window, track link changes
scm/model.py         one equation per variable from its causes + hidden-fault detector
scm/whatif.py        do() interventions, Monte Carlo futures, risk change + range
recommend/search.py  smallest single / pair fix, or diagnosis + maintenance call
explain/confidence.py edge stability, effect range, placebo test, High/Medium/Low
explain/text.py      plain-English explanations
eval/baseline.py     ordinary predictive-ML baseline (for comparison)
eval/metrics.py      precision / recall / SHD / lag + sign accuracy vs. the true graph
scripts/plot_week.py overview chart
scripts/run_discovery.py run discovery, score it, draw the graph, benchmark seeds
scripts/eval_whatif.py   what-if accuracy on an unseen week + dynamic graph chart
scripts/eval_recommender.py recommender check in simulator, confidence, ML vs causal
app/backend.py       all dashboard computations (no UI code, unit-tested)
app/theme.py         safety-signage visual identity: colours, type, cause chain, sign plates
app/svg.py           hand-drawn SVG: the live line mimic and the cause map
app/polish.py        website frame and finish: navbar, landing proof points, liquid tank, gloss, motion, footer
app/streamlit_app.py the 5-tab dashboard
tests/               unit tests
```

## Disclosure
See [DISCLOSURE.md](DISCLOSURE.md).
