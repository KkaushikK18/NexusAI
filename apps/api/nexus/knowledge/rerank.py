import hashlib
import os
from functools import lru_cache
from importlib import import_module
from pathlib import Path
from typing import Any
from urllib.request import urlopen

REPO = "https://huggingface.co/Xenova/ms-marco-TinyBERT-L-2-v2/resolve/b76bb5e1fefd66aa36cd108622d768e86c015ff1/"
FILES = {
    "onnx/model_quantized.onnx": "026c2ec3257cd351696e45bbd6040bb83cf818ba89059b4344bd6350138b62ce",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}


def directory() -> Path:
    return Path(
        os.getenv(
            "NEXUS_RERANK_DIR", str(Path.home() / ".cache" / "nexusai" / "tinybert-v2")
        )
    )


def install() -> None:
    target = directory()
    target.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        with urlopen(REPO + name, timeout=30) as response:
            content = response.read(32 * 1024 * 1024)
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError("Model checksum mismatch")
        (target / Path(name).name).write_bytes(content)


@lru_cache(maxsize=1)
def model(root: Path) -> tuple[Any, Any]:
    ort = import_module("onnxruntime")
    tokenizer_module = import_module("tokenizers")

    tokenizer = tokenizer_module.Tokenizer.from_file(str(root / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=256)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(root / "model_quantized.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    return tokenizer, session


def scores(query: str, passages: list[str]) -> list[float] | None:
    root = directory()
    if not all((root / Path(name).name).is_file() for name in FILES):
        return None
    try:
        tokenizer, session = model(root)
    except ImportError:
        return None
    import numpy as np

    batch = tokenizer.encode_batch([(query, passage) for passage in passages])
    values = {
        "input_ids": [x.ids for x in batch],
        "attention_mask": [x.attention_mask for x in batch],
        "token_type_ids": [x.type_ids for x in batch],
    }
    output = session.run(
        None,
        {
            x.name: np.asarray(values[x.name], dtype=np.int64)
            for x in session.get_inputs()
        },
    )[0]
    return [float(x) for x in output.reshape(-1)]


if __name__ == "__main__":
    install()
