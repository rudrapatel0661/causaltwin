"""The 'ordinary ML' baseline: what a typical predictive-maintenance model would say.

A gradient-boosted classifier predicts failure(t) from every sensor at t-1.
That is good at PREDICTING failures, but people then misuse it two ways:
  1. Feature importance / correlation as "what causes failure"  -> blames the decoy.
  2. Naive what-if: change one input, keep all other inputs frozen, read the new
     prediction -> ignores that changing the oven also changes core temperature,
     and credits the fan for the oven's work.
CausalTwin is compared against both, with the simulator's TRUE answer as referee.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance

OUTCOME = "failure"


def lag1_features(frame: pd.DataFrame, variables):
    feats = [v for v in variables if v != OUTCOME]
    X = frame[feats].shift(1).iloc[1:]
    y = frame[OUTCOME].iloc[1:].astype(int)
    return X, y, feats


class PredictiveBaseline:
    def fit(self, frame: pd.DataFrame, variables):
        X, y, self.features = lag1_features(frame, variables)
        self.clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
                                                  max_leaf_nodes=31, random_state=0).fit(X, y)
        self.corr = X.corrwith(y).abs().sort_values(ascending=False)
        return self

    def importance(self, frame: pd.DataFrame, variables, seed: int = 0) -> pd.Series:
        """Permutation importance on (ideally unseen) data: how much worse prediction gets
        when one sensor is shuffled."""
        X, y, _ = lag1_features(frame, variables)
        r = permutation_importance(self.clf, X, y, scoring="neg_log_loss", n_repeats=5,
                                   random_state=seed)
        return pd.Series(r.importances_mean, index=self.features).sort_values(ascending=False)

    def naive_whatif(self, history: pd.DataFrame, do: dict) -> dict:
        """Change only the chosen inputs in the latest row; everything else stays frozen."""
        row = history[self.features].iloc[[-1]]
        p0 = float(self.clf.predict_proba(row)[0, 1])
        changed = row.copy()
        for v, d in do.items():
            changed[v] = changed[v] * (1 + d)
        p1 = float(self.clf.predict_proba(changed)[0, 1])
        return {"risk_without": p0, "risk_with": p1, "change": p1 - p0}
