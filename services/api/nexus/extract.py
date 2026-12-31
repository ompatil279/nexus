"""Resource-limited document parser. Never evaluates formulas or follows links."""

import csv
import io
import json
import re
import subprocess
import sys
import zipfile

from defusedxml.ElementTree import fromstring
from pypdf import PdfReader


def office(ext: str, data: bytes) -> list[dict[str, str]]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        parts = archive.infolist()
        if (
            len(parts) > 1500
            or sum(p.file_size for p in parts) > 24 * 1024**2
            or any(p.flag_bits & 1 or p.filename.endswith(".bin") for p in parts)
        ):
            raise ValueError("Unsafe archive")
        pattern = {
            "docx": r"word/document\.xml",
            "pptx": r"ppt/slides/slide(\d+)\.xml",
            "xlsx": r"xl/worksheets/sheet(\d+)\.xml",
        }[ext]
        names = archive.namelist()
        if len(set(names)) != len(names) or "[Content_Types].xml" not in names:
            raise ValueError("Invalid package")
        shared = []
        if ext == "xlsx" and "xl/sharedStrings.xml" in names:
            shared = [
                "".join(s.itertext())
                for s in fromstring(archive.read("xl/sharedStrings.xml"))
            ]
        pages = []
        for name in sorted(
            names, key=lambda n: int((re.findall(r"\d+", n) or ["0"])[-1])
        ):
            if not re.fullmatch(pattern, name):
                continue
            root = fromstring(archive.read(name))
            values = []
            for element in root.iter():
                if ext == "xlsx" and element.tag.endswith("}c"):
                    v = element.findtext("{*}v")
                    if element.get("t") == "s":
                        v = shared[int(v)]
                    elif element.get("t") == "inlineStr":
                        v = "".join(element.itertext())
                    if v:
                        values.append(f"{element.get('r')} {v}")
                elif ext != "xlsx" and element.tag.endswith("}t") and element.text:
                    values.append(element.text)
            pages.append({"location": name, "text": "\n".join(values)})
        return pages


def ocr(data: bytes, number: int) -> str:
    """Rasterize one PDF page at a bounded size. Do not pass PDF bytes to OCR."""
    image = subprocess.run(
        [
            "/usr/bin/pdftoppm",
            "-f",
            str(number),
            "-l",
            str(number),
            "-singlefile",
            "-scale-to",
            "1800",
            "-gray",
            "-",
        ],
        input=data,
        capture_output=True,
        timeout=4,
        check=True,
        env={},
    ).stdout
    if not image.startswith(b"P5"):
        raise ValueError("Invalid raster")
    result = subprocess.run(
        ["/usr/bin/tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
        input=image,
        capture_output=True,
        timeout=5,
        check=True,
        env={"OMP_THREAD_LIMIT": "1"},
    )
    return result.stdout.decode("utf8")


def extract(ext: str, data: bytes) -> list[dict[str, str]]:
    pages = []
    if ext == "pdf":
        reader = PdfReader(io.BytesIO(data), strict=True)
        if reader.is_encrypted or len(reader.pages) > 100:
            raise ValueError("Invalid PDF")
        for i, page in enumerate(reader.pages, 1):
            text = page.extract_text()
            if not text.strip() and page.images:
                pages.append({"location": f"Page {i} (OCR)", "text": ocr(data, i)})
            else:
                pages.append({"location": f"Page {i}", "text": text})
    elif ext in ("docx", "xlsx", "pptx"):
        pages = office(ext, data)
    elif ext in ("txt", "md", "csv"):
        text = data.decode("utf-8-sig")
        if ext == "csv":
            for row in csv.reader(io.StringIO(text), strict=True):
                if len(row) > 1024:
                    raise ValueError("Too many columns")
        pages = [{"location": "File", "text": text}]
    else:
        raise ValueError("Unknown type")
    pages = [p for p in pages if p["text"].strip()]
    if (
        not pages
        or len(pages) > 100
        or sum(len(p["text"]) for p in pages) > 1000000
        or any("\x00" in p["text"] for p in pages)
    ):
        raise ValueError("Invalid content")
    return pages


if __name__ == "__main__":
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    print(json.dumps(extract(sys.argv[1], sys.stdin.buffer.read())))
