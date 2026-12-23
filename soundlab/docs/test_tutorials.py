"""Execute the self-contained Python tutorials in reading order, one page at a time."""

import re
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "page",
    [
        "index",
        "analysis",
        "annotations",
        "detection",
        "representations",
        "features",
        "pulses",
    ],
)
def test_tutorial(page: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    source = Path(__file__).with_name(f"{page}.md")
    text = source.read_text(encoding="utf-8")
    blocks = list(re.finditer(r"^```python\n(.*?)^```$", text, re.M | re.S))
    assert blocks
    namespace = {}
    for block in blocks:
        # Keep tracebacks aligned with the lines in the Markdown source.
        offset = text.count("\n", 0, block.start(1))
        exec(compile("\n" * offset + block[1], str(source), "exec"), namespace)

    if page == "index":
        assert namespace["stats"].mean[0] == 3000
    elif page == "annotations":
        rows = namespace["rows"]
        calls = namespace["calls"]
        assert [(r["id"], r["channel"], r["mean_peak_hz"]) for r in rows] == [
            (calls[0].id, 0, 3000),
            (calls[0].id, 1, 4500),
            (calls[1].id, 0, 3000),
        ]
        namespace["folder"].cleanup()
