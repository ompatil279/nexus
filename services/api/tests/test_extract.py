import io
from zipfile import ZipFile

import pytest

from nexus.extract import extract


@pytest.mark.parametrize(
    ("ext", "name", "body"),
    [
        ("docx", "word/document.xml", "<w:t>Evidence</w:t>"),
        ("pptx", "ppt/slides/slide2.xml", "<w:t>Evidence</w:t>"),
        (
            "xlsx",
            "xl/worksheets/sheet1.xml",
            '<w:c r="A1" t="inlineStr"><w:t>Evidence</w:t></w:c>',
        ),
    ],
)
def test_office(ext: str, name: str, body: str) -> None:
    data = io.BytesIO()
    with ZipFile(data, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr(name, f'<doc xmlns:w="urn:fixture">{body}</doc>')
    result = extract(ext, data.getvalue())
    assert result[0]["location"] == name and "Evidence" in result[0]["text"]


@pytest.mark.parametrize("ext", ["csv", "md", "txt"])
def test_text(ext: str) -> None:
    assert extract(ext, b"test,42")[0]["text"] == "test,42"
    with pytest.raises(ValueError):
        extract(ext, b"\x00")


def test_scanned_page() -> None:
    """Image-only synthetic PDF. The text exists only as grayscale pixels."""
    import json
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-I", str(root / "nexus" / "extract.py"), "pdf"],
        input=(root / "tests" / "fixtures" / "scan.pdf").read_bytes(),
        env={},
        capture_output=True,
        check=True,
        timeout=15,
    )
    page = json.loads(result.stdout)[0]
    assert page["location"] == "Page 1 (OCR)"
    assert page["text"].strip() == "Nexus evidence"
