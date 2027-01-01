"""Local ONNX encoder. Files are supplied by the host, never downloaded."""

import hashlib
from pathlib import Path


def model(folder: Path):
    import onnxruntime as rt
    from tokenizers import Tokenizer

    tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tok.enable_truncation(max_length=128)
    opt = rt.SessionOptions()
    opt.intra_op_num_threads = 3
    return tok, rt.InferenceSession(
        str(folder / "onnx/model_quantized.onnx"),
        sess_options=opt,
        providers=["CPUExecutionProvider"],
    )


def infer(m, items):
    """Length-local padding, masked pooling. Do not mutate the shared tokenizer."""
    import numpy as np

    width = max(len(t.ids) for t in items)
    values = {}
    for name, key in (
        ("input_ids", "ids"),
        ("attention_mask", "attention_mask"),
        ("token_type_ids", "type_ids"),
    ):
        values[name] = np.array(
            [getattr(t, key) + [0] * (width - len(t.ids)) for t in items], dtype="int64"
        )
    states = m.run(None, {i.name: values[i.name] for i in m.get_inputs()})[0]
    mask = values["attention_mask"][:, :, None].astype("float32")
    vectors = (states * mask).sum(axis=1) / mask.sum(axis=1)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.all(np.isfinite(norms)) or not np.all(norms):
        raise ValueError("Invalid model response")
    return (vectors / norms).tolist()


class LocalEncoder:
    """Mean-pooled MiniLM. Use a trusted model and tokenizer with matching vocabularies."""

    def __init__(self, path: str | Path):
        folder = Path(path)
        self.tokenizer, self.session = model(folder)
        with (folder / "onnx/model_quantized.onnx").open("rb") as f:
            self.identity = (
                hashlib.file_digest(f, "sha256").hexdigest()
                + hashlib.sha256((folder / "tokenizer.json").read_bytes()).hexdigest()
            )

    def __call__(self, text: str) -> list[float]:
        return infer(self.session, [self.tokenizer.encode(text)])[0]
