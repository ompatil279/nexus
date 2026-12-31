from pathlib import Path
from uuid import uuid4

import pytest

from nexus.index import Passage
from nexus.retrieval import search


def test_labelled_retrieval(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_INDEX", str(tmp_path))
    key = uuid4(), uuid4()
    corpus = [
        "Travel reimbursement claims must reach payroll by Friday.",
        "The laboratory calibrates pressure gauges every six months.",
        "Full-time staff may work remotely on Wednesday.",
        "The recruitment pilot launches in Pune on 14 July.",
        "An annual subscription costs 480 rupees per seat.",
    ]
    cases = [
        ("What day are travel expenses due?", 0),
        ("How often are pressure gauges calibrated?", 1),
        ("When can staff work from home?", 2),
        ("Where does the recruitment pilot launch?", 3),
        ("What is the price of a yearly subscription?", 4),
        ("Who won the tennis tournament?", None),
        ("What is the warranty on a laptop?", None),
        ("Is the pilot launching in 2031?", None),
    ]
    parts = [
        Passage(uuid4(), "Policy", 1, f"Page {i + 1}", 0, text)
        for i, text in enumerate(corpus)
    ]
    for question, expected in cases:
        hits = search(key, parts, question)
        print(question, hits[0]["location"] if hits else "abstained")
        if expected is None:
            assert not hits
        else:
            assert hits and hits[0]["source"] == parts[expected].source
            assert hits[0]["excerpt"] == corpus[expected]
    assert search((uuid4(), uuid4()), [], cases[0][0]) == []


def test_unseen_questions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_INDEX", str(tmp_path))
    key = uuid4(), uuid4()
    corpus = [
        "The Atlas engineering team tests sensors at the Pune facility.",
        "A supplier must register an invoice within 30 days of delivery.",
        "The employee shuttle leaves from the north gate at seven in the morning.",
        "Research assistants must wear safety goggles in the optics lab.",
    ]
    parts = [
        Passage(uuid4(), "Manual", 1, f"Page {i + 1}", 0, text)
        for i, text in enumerate(corpus)
    ]
    results = []
    for question, expected in [
        ("Where are the sensors tested?", 0),
        ("How long does a supplier have to register an invoice?", 1),
        ("Where does the employee shuttle depart?", 2),
        ("What should assistants wear in the optics lab?", 3),
        ("What is the cafeteria lunch menu?", None),
        ("Who is the chief executive?", None),
    ]:
        hits = search(key, parts, question)
        results.append(
            (hits[0]["excerpt"] if hits else None)
            == (corpus[expected] if expected is not None else None)
        )
    print(
        "Unseen top-1",
        sum(results[:4]),
        "/4, correct abstentions",
        sum(results[4:]),
        "/2",
    )
    assert sum(results[:4]) >= 3 and all(results[4:])
