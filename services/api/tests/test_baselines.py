import json

import numpy as np
import pytest

from nexus.baselines import evaluate, record


def rows():
    return [["x", "value", "label"]] + [
        [str(i), str(3 * i + 1), str(i % 2)] for i in range(50)
    ]


def test_holdout(tmp_path):
    data = rows()
    r = evaluate(data, "value", ["x"], "regression")
    assert not set(r["train"]) & set(r["test"])
    assert len(r["test"]) == 10
    data[1 + r["train"][0]][0] = ""
    for i in r["test"]:
        data[i + 1][0] = "100000"
    repeated = evaluate(data, "value", ["x"], "regression")
    assert repeated["medians"] == [np.median(r["train"][1:])]
    assert repeated["mean"][0] < 50
    assert repeated == evaluate(data, "value", ["x"], "regression")
    run = record(tmp_path, "abc", repeated)
    path = next(tmp_path.rglob("evaluation.json"))
    assert run in str(path) and json.loads(path.read_text()) == repeated


def test_classes():
    result = evaluate(rows(), "label", ["x"], "classification")
    assert result["metric"] == "accuracy" and 0 <= result["score"] <= 1
    with pytest.raises(ValueError):
        evaluate(rows(), "label", ["label"], "classification")
