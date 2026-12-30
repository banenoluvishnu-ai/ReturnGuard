from functools import lru_cache

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

MODEL = "synthetic-logistic-v1"


@lru_cache
def model():
    rng = np.random.default_rng(404)
    x = rng.integers([0, 0, 0, 0], [9, 2, 2, 2], size=(2500, 4))
    logit = x @ [0.86, 3.6, 1.8, 1.6] - 4.5
    y = rng.binomial(1, 1 / (1 + np.exp(-logit)))
    return make_pipeline(StandardScaler(), LogisticRegression()).fit(x, y)


def assess(f):
    features = [
        min(f["recent"], 8),
        int(f["reused"]),
        int(f["age"] > f["window"]),
        int(not f["unused"]),
    ]
    score = round(float(model().predict_proba([features])[0, 1]) * 100)
    flags = []
    if f["recent"] >= 3:
        flags.append("Three or more recent returns")
    if score >= 55:
        flags.append("Elevated review score")
    return dict(score=score, features=features, model=MODEL, flags=flags)
