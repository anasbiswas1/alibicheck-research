"""The risk score r = sigmoid(w . x + b) (plan v2, Section 4.4, Equation 8), fitted on development agents only."""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression

import features


@dataclass
class Score:
    names: tuple
    w: list
    b: float

    def __call__(self, row: dict) -> float:
        z = self.b + sum(wi * float(row[n]) for wi, n in zip(self.w, self.names))
        return float(1.0 / (1.0 + np.exp(-z)))

    def as_dict(self):
        return {"names": list(self.names), "w": [float(x) for x in self.w], "b": float(self.b)}

    def dumps(self) -> str:
        return json.dumps(self.as_dict(), indent=2)

    @staticmethod
    def loads(s: str) -> "Score":
        d = json.loads(s)
        return Score(tuple(d["names"]), d["w"], d["b"])


def fit(rows, labels, names=features.FEATURES, C: float = 1.0) -> Score:
    """rows: list of feature dicts; labels: 1 = compromised. A score variant drops names and is refitted."""
    X = np.array([[float(r[n]) for n in names] for r in rows], float)
    y = np.asarray(labels, int)
    if len(set(y)) < 2:
        raise ValueError("both classes are needed to fit the score")
    m = LogisticRegression(C=C, max_iter=1000)
    m.fit(X, y)
    return Score(tuple(names), list(m.coef_[0]), float(m.intercept_[0]))
