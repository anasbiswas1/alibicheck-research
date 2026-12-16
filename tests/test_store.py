"""The call store: part files written once, read back with the single file of earlier notebooks, cut lines skipped."""
import json
import os
import tempfile
from pathlib import Path

import store


def test_parts_single_file_and_cut_lines():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "c.jsonl"
        path.write_text(json.dumps({"key": "a", "value": {"text": "old"}}) + "\n" + '{"key": "b", "val')
        s1 = store.CallStore(path)
        assert len(s1) == 1 and s1.skipped == 1
        s1.put_many([("b", {"text": "x"}), ("c", {"text": "y"})])
        s1.put_many([])
        s1.put_many([("d", {"text": "z"})])
        assert len(list(s1.parts.glob("*.jsonl"))) == 2
        assert path.read_text().count("\n") == 1          # the single file is never appended to
        (s1.parts / "zz_cut.jsonl").write_text('{"key": "e", "value": {"text": "w"}}\n{"key": "f", "va')
        s2 = store.CallStore(path)
        assert {k: v["text"] for k, v in s2.data.items()} == {"a": "old", "b": "x", "c": "y", "d": "z", "e": "w"}
        assert s2.skipped == 2 and s2.new_calls == 0
