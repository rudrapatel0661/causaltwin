# Disclosure

* **Data:** 100% simulated by `sim/factory.py`, written for this project. No real plant data is used.
* **Method credit:** `discovery/pcmci\_lite.py` adapts the idea of PCMCI (Runge et al., 2019, *Science Advances*): the PC1 parent-selection and MCI test steps. It is a simplified implementation written for this project (linear partial-correlation tests, Benjamini-Hochberg FDR correction). The tigramite library was not used.
* **Modelling choices:** the failure model can be a noisy-OR (each cause acts as an independent failure mechanism), a standard causal-modelling assumption. It is chosen by cross-validation against logistic and boosted-tree alternatives. Note that the simulator's failure rule also has this "burn OR trip" shape, so this choice suits the demo plant; on a real plant, the cross-validation would decide.
* **Libraries:** NumPy, pandas, SciPy, scikit-learn, NetworkX, Streamlit, Plotly, Matplotlib, pytest.
* **Design assets:** the dashboard uses the Anton and Fira Sans typefaces, loaded from Google Fonts (SIL Open Font License). The colours follow the ISO 7010 safety-sign colour meanings; the signage-style layout and cause-chain component (`app/theme.py`) were designed for this project.
* **AI assistance:** Claude (Anthropic) drafted most of the code, tests and dashboard design, working from my requirements and our design discussions. I ran and tested every module on my own machine, reviewed the results, chose the design direction, and can explain how each part works.
* **Timeline:** design planning on 29–30 Nov 2026 (no code). All code written during the official build phase, 1–6 Dec 2026.
* \- Demo video narration: voice generated with Clipchamp text-to-speech from a script written with Claude's help; the screen recording is my own live run of the app.

