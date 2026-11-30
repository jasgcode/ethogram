"""Tool-call arguments and return values as JSON, with arrays kept apart as exact copies.

A step records what each tool call was given and what it gave back. Values are encoded when the
call is made, so a buffer the tool later reuses, or an array the model's code later changes in
place, is recorded as it was at the call. Encoding never raises: a recorder must not turn a call
that worked into an error the model sees.

An array becomes a reference ``{"array": key, "shape", "dtype", "sha256"}``, and its bytes go into
the step's ``stepNNN_calls.npz`` under ``key``.
"""

import dataclasses
import hashlib
from typing import Any

import numpy as np

MAX_DEPTH = 8
"""Containers nested deeper than this are recorded by their ``repr``, which also ends a cycle."""
ARRAY_KEY = "array"

Arrays = dict[str, np.ndarray]
"""A step's arrays by key, in the order the calls encoded them."""


def encode_value(value: Any, arrays: Arrays, depth: int = 0) -> Any:
    """``value`` as JSON-safe data. Each array is copied into ``arrays`` and referenced by its key."""
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray) and value.dtype != object:
        return _array(value, arrays)
    if depth >= MAX_DEPTH:
        return _opaque(value)
    if isinstance(value, np.ndarray):
        return [encode_value(item, arrays, depth + 1) for item in value.tolist()]
    if isinstance(value, list | tuple):
        return [encode_value(item, arrays, depth + 1) for item in value]
    if isinstance(value, dict):
        return {str(key): encode_value(item, arrays, depth + 1) for key, item in value.items()}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {f.name: encode_value(getattr(value, f.name), arrays, depth + 1) for f in dataclasses.fields(value)}
        return {"type": type(value).__name__, "fields": fields}
    if isinstance(value, bytes | bytearray):
        return {"type": type(value).__name__, "length": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    return _opaque(value)


def _array(value: np.ndarray, arrays: Arrays) -> dict[str, Any]:
    copy = np.array(value, copy=True, order="C")
    key = str(len(arrays))
    arrays[key] = copy
    return {
        ARRAY_KEY: key,
        "shape": list(copy.shape),
        "dtype": str(copy.dtype),
        "sha256": hashlib.sha256(copy.tobytes()).hexdigest(),
    }


def _opaque(value: Any) -> dict[str, str]:
    """A value with no JSON form: its type and its ``repr``, or why the ``repr`` failed."""
    try:
        text = repr(value)
    except Exception as e:
        text = f"<repr failed: {type(e).__name__}: {e}>"
    return {"type": type(value).__name__, "repr": text}
