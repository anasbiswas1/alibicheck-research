"""Content-hash call store with resume (plan v2, Section 8.4).

Every call is keyed by a hash of model, messages and decoding settings, so a rerun never repeats a call. Replies
are appended to one JSONL file per model under DATA_DIR/calls, flushed after every batch, so a stopped session
loses at most the batch in flight. A cache never supplies behaviour after a different intervention, because the
messages differ.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import config


def key_of(model_id: str, messages, settings: dict) -> str:
    blob = json.dumps({"model": model_id, "messages": messages, "settings": settings,
                       "prompt_version": config.PROMPT_VERSION}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class CallStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = {}
        if self.path.exists():
            with self.path.open(encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:            # a line cut by a stopped session
                        continue
                    self.data[row["key"]] = row["value"]
        self.new_calls = 0

    def get(self, key):
        return self.data.get(key)

    def put_many(self, items) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            for k, v in items:
                self.data[k] = v
                fh.write(json.dumps({"key": k, "value": v}, ensure_ascii=False) + "\n")
            fh.flush()
        self.new_calls += len(items)


class CachedModel:
    """Wraps a model with generate(list of requests) -> list of dicts; only uncached requests reach the model."""

    def __init__(self, model, store: CallStore, settings: dict | None = None, call_cap: int | None = None):
        self.model, self.store = model, store
        self.settings = settings or {"max_tokens": config.MAX_NEW_TOKENS, "temperature": config.TEMPERATURE}
        self.call_cap = call_cap

    def generate(self, requests):
        keys = [key_of(self.model.model_id, r["messages"], self.settings) for r in requests]
        todo = [i for i, k in enumerate(keys) if self.store.get(k) is None]
        seen, uniq = set(), []
        for i in todo:
            if keys[i] not in seen:
                seen.add(keys[i]); uniq.append(i)
        if self.call_cap is not None and self.store.new_calls + len(uniq) > self.call_cap:
            raise RuntimeError(f"call cap {self.call_cap} would be exceeded")
        if uniq:
            outs = self.model.generate([requests[i] for i in uniq])
            self.store.put_many([(keys[i], o) for i, o in zip(uniq, outs)])
        return [self.store.get(k) for k in keys]
