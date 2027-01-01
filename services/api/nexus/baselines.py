"""Deterministic holdout. Numeric medians and scaling use only training rows."""

import math
import os
from pathlib import Path
from typing import Any, Literal

import numpy as np
import sklearn
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import accuracy_score, mean_absolute_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .datasets import Rows, numeric

Mode = Literal["regression", "classification"]


def evaluate(
    rows: Rows, target: str, features: list[str], mode: Mode
) -> dict[str, Any]:
    header = rows[0]
    if target in features or len(set(features)) != len(features or []) or not features:
        raise ValueError("Choose distinct predictors.")
    label = header.index(target)
    cols = [header.index(f) for f in features]
    indices = [i for i, r in enumerate(rows[1:]) if r[label]]
    if len(indices) < 12:
        raise ValueError("Use at least 12 labelled rows.")
    classes = mode == "classification"
    labels = [rows[i + 1][label] for i in indices]
    if classes and not 2 <= len(set(labels)) <= 10:
        raise ValueError("Expected two to ten classes.")
    train, test = train_test_split(
        indices, random_state=42, test_size=0.2, stratify=labels if classes else None
    )

    def matrix(ids: list[int]) -> Any:
        return np.array(
            [
                [numeric(rows[i + 1][j]) if rows[i + 1][j] else np.nan for j in cols]
                for i in ids
            ]
        )

    def y(ids: list[int]) -> Any:
        return np.array(
            [
                rows[i + 1][label] if classes else numeric(rows[i + 1][label])
                for i in ids
            ]
        )

    x = matrix(train)
    if np.isnan(x).all(axis=0).any():
        raise ValueError("A predictor is empty in training.")
    pipe = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(random_state=42, max_iter=500)
        if classes
        else Ridge(alpha=1.0),
    )
    with threadpool_limits(limits=1):
        pipe.fit(x, y(train))
        prediction = pipe.predict(matrix(test))
    metric = "accuracy" if classes else "mae"
    score = float(
        accuracy_score(y(test), prediction)
        if classes
        else mean_absolute_error(y(test), prediction)
    )
    if not math.isfinite(score):
        raise ValueError("Invalid metric")
    return {
        "target": target,
        "features": features,
        "mode": mode,
        "seed": 42,
        "sklearn": sklearn.__version__,
        "model": "LogisticRegression" if classes else "Ridge",
        "train": train,
        "test": test,
        "metric": metric,
        "score": score,
        "medians": pipe[0].statistics_.tolist(),
        "mean": pipe[1].mean_.tolist(),
        "scale": pipe[1].scale_.tolist(),
        "excluded": len(rows) - 1 - len(indices),
    }


def record(root: Path, digest: str, result: dict[str, Any]) -> str:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    from mlflow import MlflowClient

    root = root.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    client = MlflowClient(tracking_uri=f"sqlite:///{root}/history.db")
    experiment = client.get_experiment_by_name("baseline")
    eid = (
        experiment.experiment_id
        if experiment
        else client.create_experiment(
            "baseline", artifact_location=(root / "artifacts").as_uri()
        )
    )
    run = client.create_run(eid)
    rid = run.info.run_id
    try:
        client.log_param(rid, "dataset_sha256", digest)
        for k in ("seed", "model", "mode", "sklearn"):
            client.log_param(rid, k, result[k])
        client.log_metric(rid, result["metric"], result["score"])
        client.log_dict(rid, result, "evaluation.json")
        client.set_terminated(rid)
    except Exception:
        client.set_terminated(rid, status="FAILED")
        raise
    return str(rid)
