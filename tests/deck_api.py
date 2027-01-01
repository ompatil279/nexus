from durable import setup


def sample():
    c, scope, _ = setup()
    case = {
        "name": "Example",
        "opening": 1200000,
        "receipts": 250000,
        "fixed": 220000,
        "hires": 2,
        "salary": 50000,
    }
    sid = (
        c.post("scenario", json={**scope, "assumptions": case})
        .raise_for_status()
        .json()["id"]
    )
    book = c.post("sample-research", json=scope).raise_for_status().json()["id"]
    outline = {
        "brand": "Northwind",
        "accent": "#6742CF",
        "titles": [
            "Investment outlook",
            "Market evidence",
            "Cash flow projection",
            "Hiring cost sensitivity",
        ],
        "notes": [
            "Review the assumptions.",
            "Verify the source.",
            "Cash flow G5 to G16.",
            "Sensitivity C5 to C9.",
        ],
    }
    return c, {
        **scope,
        "outline": outline,
        "scenario_id": sid,
        "notebook_id": book,
        "article": 0,
        "approved": True,
    }


if __name__ == "__main__":
    c, body = sample()
    other, second = sample()
    for invalid in [
        {"approved": False},
        {"article": 2},
        {"scenario_id": second["scenario_id"]},
        {"notebook_id": second["notebook_id"]},
    ]:
        assert c.post("save-deck", json={**body, **invalid}).status_code == 422
    assert other.post("save-deck", json=body).status_code == 403
    c.post("save-deck", json=body).raise_for_status()
    assert c.post("decks", json=body).json()[0]["outline"] == body["outline"]
    print("Evidence approval and cross-project denial passed")
