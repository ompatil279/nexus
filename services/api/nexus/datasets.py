"""Bounded, read-only CSV and XLSX profiling. Treat formulas as unsupported."""

import base64
import csv
import hashlib
import io
import math
import statistics
import zipfile
from collections import Counter
from typing import Any, Literal

from openpyxl import load_workbook
from pydantic import Field

from .workspaces import Project


class Upload(Project):
    format: Literal["csv", "xlsx"]
    payload: str = Field(min_length=1, max_length=700000)


Rows = list[list[str]]


def cell(value: Any) -> str:
    result = "" if value is None else str(value).strip()
    if len(result) > 500 or "\x00" in result:
        raise ValueError("Invalid cell")
    return result


def read(body: Upload) -> tuple[str, Rows]:
    data = base64.b64decode(body.payload, validate=True)
    if len(data) > 524288:
        raise ValueError("Too large")
    rows: Rows = []
    if body.format == "csv":
        for row in csv.reader(io.StringIO(data.decode("utf-8-sig")), strict=True):
            if len(rows) > 5000 or len(row) > 40:
                raise ValueError("Too many cells")
            if row:
                rows.append([cell(v) for v in row])
    else:
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            parts = package.infolist()
            if (
                len(parts) > 500
                or sum(p.file_size for p in parts) > 12 * 1024**2
                or any(
                    p.flag_bits & 1 or p.filename.lower().endswith(".bin")
                    for p in parts
                )
            ):
                raise ValueError("Unsupported archive")
        book = load_workbook(io.BytesIO(data), read_only=True, keep_links=False)
        try:
            sheet = book.worksheets[0]
            for line in sheet.iter_rows(max_col=41, max_row=5002):
                if any(c.data_type == "f" for c in line) or line[40].value is not None:
                    raise ValueError("Use plain values and at most 40 columns.")
                values = [cell(c.value) for c in line[:40]]
                if not rows:
                    while values and not values[-1]:
                        values.pop()
                elif any(values[len(rows[0]) :]):
                    raise ValueError("Missing header")
                if any(values):
                    rows.append(values[: len(rows[0])] if rows else values)
            if (sheet.max_row or 0) > 5001 or (sheet.max_column or 0) > 40:
                raise ValueError("Sheet dimensions exceed limits")
        finally:
            book.close()
    if (
        len(rows) < 2
        or len(rows) > 5001
        or not rows[0]
        or not all(rows[0])
        or len(set(rows[0])) != len(rows[0])
        or any(len(r) != len(rows[0]) for r in rows)
        or any(len(k) > 80 for k in rows[0])
    ):
        raise ValueError("Expected unique headers and rectangular rows.")
    return hashlib.sha256(data).hexdigest(), rows


def numeric(s: str) -> float:
    value = float(s)
    if not math.isfinite(value) or abs(value) > 1e15:
        raise ValueError("Out of range")
    return value


def profile(rows: Rows) -> dict[str, Any]:
    stats = []
    for name, values in zip(rows[0], zip(*rows[1:], strict=True), strict=True):
        present = [v for v in values if v]
        item: dict[str, Any] = {
            "name": name,
            "missing": len(values) - len(present),
            "distinct": len(set(present)),
            "kind": "empty",
        }
        if present:
            try:
                numbers = [numeric(v) for v in present]
                low, high = min(numbers), max(numbers)
                bins = [0] * 8
                for v in numbers:
                    bins[min(7, int(8 * (v - low) / (high - low or 1)))] += 1
                item.update(
                    kind="numeric",
                    low=low,
                    high=high,
                    median=statistics.median(numbers),
                    bins=bins,
                )
            except ValueError:
                item.update(kind="category", top=Counter(present).most_common(5))
        stats.append(item)
    return {
        "count": len(rows) - 1,
        "columns": stats,
        "duplicates": len(rows) - 1 - len({tuple(r) for r in rows[1:]}),
    }
