from pathlib import Path
from uuid import uuid4

import pytest

from nexus.encoder import embed
from nexus.index import chunks, collection, index, opened, purge


def test_overlap() -> None:
    text = "market demand " * 120
    parts = list(chunks(uuid4(), "a", 1, [{"location": "Page 3", "text": text}]))
    assert len(parts) > 1
    assert parts[0].text[-96:] == parts[1].text[:96]
    assert all(
        p.location == "Page 3" and text[p.offset : p.offset + len(p.text)] == p.text
        for p in parts
    )


def test_durable_index(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEXUS_INDEX", str(tmp_path))
    key = uuid4(), uuid4()
    sid = uuid4()
    parts = list(
        chunks(
            sid,
            "evidence.pdf",
            1,
            [{"location": "Page 1", "text": "Travel reimbursement is due on Monday."}],
        )
    )
    with opened(key) as db:
        index(db, parts)
    with opened(key) as db:
        index(db, parts)
        assert db.count(collection).count == 1
        matches = db.query_points(
            collection, query=embed(["When is travel paid?"])[0]
        ).points
        assert matches[0].id == parts[0].id
        assert matches[0].payload == {"source": str(sid)}
    with opened((uuid4(), key[1])) as db:
        assert db.count(collection).count == 0
    purge(key, sid)
    with opened(key) as db:
        assert db.count(collection).count == 0
