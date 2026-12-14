"""Content-hash call store with resume (plan v2, Section 8.4).

Every call is keyed by a hash of model, messages and decoding settings, so a rerun never repeats a call. Replies
are appended to one JSONL file per model under DATA_DIR/calls, flushed after every batch, so a stopped session
loses at most the batch in flight. A cache never supplies behaviour after a different intervention, because the
messages differ.
"""
from __future__ import annotations

import hashlib
import json
import time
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
        lines = "".join(json.dumps({"key": k, "value": v}, ensure_ascii=False) + "\n" for k, v in items)
        for attempt in range(6):                    # Drive sometimes refuses a write for a moment
            try:
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(lines)
                    fh.flush()
                break
            except OSError:
                if attempt == 5:
                    raise
                time.sleep(2 * (attempt + 1))
        for k, v in items:
            self.data[k] = v
        self.new_calls += len(items)

    def __len__(self) -> int:
        return len(self.data)


class CachedModel:
    """Wraps a model with generate(list of requests) -> list of dicts; only uncached requests reach the model.

    A request may carry its own decoding settings ("settings", e.g. max_tokens), which are part of its key. New
    replies are written to the store after every chunk, so a stopped session resumes from the last chunk. call_cap
    bounds the size of the store itself, so the cap holds across sessions."""

    def __init__(self, model, store: CallStore, settings: dict | None = None, call_cap: int | None = None,
                 chunk: int | None = None):
        self.model, self.store = model, store
        self.settings = settings or {"max_tokens": config.MAX_NEW_TOKENS, "temperature": config.TEMPERATURE}
        self.call_cap = call_cap
        self.chunk = chunk or config.STORE_CHUNK
        self.errors = 0                             # requests that failed after retries (not stored)

    def _settings(self, r) -> dict:
        return {**self.settings, **r.get("settings", {})}

    def generate(self, requests):
        keys = [key_of(self.model.model_id, r["messages"], self._settings(r)) for r in requests]
        todo = [i for i, k in enumerate(keys) if self.store.get(k) is None]
        seen, uniq = set(), []
        for i in todo:
            if keys[i] not in seen:
                seen.add(keys[i]); uniq.append(i)
        if self.call_cap is not None and len(self.store) + len(uniq) > self.call_cap:
            raise RuntimeError(f"call cap {self.call_cap} would be exceeded ({len(self.store)} stored, "
                               f"{len(uniq)} new)")
        failed = {}
        for a in range(0, len(uniq), self.chunk):
            part = uniq[a:a + self.chunk]
            outs = self.model.generate([{**requests[i], "settings": self._settings(requests[i])} for i in part])
            self.store.put_many([(keys[i], o) for i, o in zip(part, outs) if not o.get("error")])
            failed.update({keys[i]: o for i, o in zip(part, outs) if o.get("error")})
        self.errors += len(failed)
        return [self.store.get(k) if self.store.get(k) is not None else failed[k] for k in keys]
