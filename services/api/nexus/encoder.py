"""Pinned Sentence Transformers MiniLM model, CPU inference through ONNX Runtime."""

import hashlib
import os
import shutil
import tempfile
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parents[3] / ".nexus"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = {
    "onnx/model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}


def folder() -> Path:
    return Path(os.environ.get("NEXUS_ENCODER", str(BASE / "encoder")))


def verified(path: Path, expected: str) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


def install() -> None:
    root = folder()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    for file, digest in FILES.items():
        dst = root / Path(file).name
        if verified(dst, digest):
            continue
        url = f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REV}/{file}"
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            src = Path(tmp) / dst.name
            with (
                urllib.request.urlopen(url, timeout=120) as response,
                src.open("wb") as stream,
            ):
                shutil.copyfileobj(response, stream)
            if not verified(src, digest):
                raise ValueError("Invalid model download")
            src.replace(dst)


@lru_cache(maxsize=1)
def model() -> tuple[Any, Any]:
    import onnxruntime as rt
    from tokenizers import Tokenizer

    root = folder()
    if not all(verified(root / Path(f).name, d) for f, d in FILES.items()):
        raise FileNotFoundError("Run python -m nexus.encoder first")
    opts = rt.SessionOptions()
    opts.intra_op_num_threads = 2
    tok = Tokenizer.from_file(str(root / "tokenizer.json"))
    tok.enable_truncation(max_length=256)
    tok.enable_padding()
    return tok, rt.InferenceSession(
        str(root / "model.onnx"), sess_options=opts, providers=["CPUExecutionProvider"]
    )


def embed(texts: list[str]) -> list[list[float]]:
    import numpy as np

    tok, session = model()
    vectors: list[list[float]] = []
    for i in range(0, len(texts), 16):
        batch = tok.encode_batch(texts[i : i + 16])
        mask = np.array([e.attention_mask for e in batch], dtype=np.int64)
        hidden = session.run(
            None,
            {
                "input_ids": np.array([e.ids for e in batch], dtype=np.int64),
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(mask),
            },
        )[0]
        pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(
            axis=1, keepdims=True
        )
        vectors.extend(
            (pooled / np.linalg.norm(pooled, axis=1, keepdims=True)).tolist()
        )
    return vectors


if __name__ == "__main__":
    install()
