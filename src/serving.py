"""Local model serving for every model call from notebook 02 on (plan v2, Section 5.4).

One model at a time is served by vLLM's OpenAI-compatible server in its own process group. Requests go to it from a
pool of threads; the server batches them. For ticket decisions the probability of the decision word is read from
the reply's token log-probabilities (for B3). A failed request is retried and, if it still fails, returned with an
error and not written to the call store; a chunk in which most requests fail stops the run, so a dead server never
fills the records with unreadable replies.

Dry run (ALIBICHECK_DRY_RUN=1, set only by the offline test of a notebook): no server is started and the stand-in
of src/standin.py answers. Nothing it produces is a result.
"""
from __future__ import annotations

import json
import math
import os
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import config

DRY_RUN = os.environ.get("ALIBICHECK_DRY_RUN") == "1"


# ============================================================ server
def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", port)) == 0


def served_model(port: int):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=3) as r:
            data = json.loads(r.read())
            return data["data"][0]["id"] if data.get("data") else None
    except Exception:
        return None


def gpu_info() -> dict:
    try:
        import torch
        if not torch.cuda.is_available():
            return {"gpu": None}
        p = torch.cuda.get_device_properties(0)
        return {"gpu": torch.cuda.get_device_name(0), "capability": f"{p.major}.{p.minor}",
                "memory_gib": round(p.total_memory / 2**30, 2)}
    except Exception as e:
        return {"gpu": None, "why": type(e).__name__}


def offload_gib(tag: str, memory_gib) -> int:
    """GiB of weights kept in CPU memory when the card cannot hold the weights, one full-length sequence and the
    overhead within its fraction. 0 on any card that holds them; no card is named."""
    if not memory_gib:
        return 0
    m = config.MODELS[tag]
    need = m["weights_gib"] + config.SERVE["max_len"] * m["kv_bytes_per_token"] / 2**30 + config.SERVE["overhead_gib"]
    return max(0, math.ceil(need - config.SERVE["frac"] * memory_gib))


def fp8_ok(info: dict) -> bool:
    """FP8 key-value cache on cards of compute capability 8.9 or above (amendment 5)."""
    try:
        major, minor = (int(x) for x in str(info.get("capability", "0.0")).split("."))
    except ValueError:
        return False
    return (major, minor) >= (8, 9)


class Server:
    """vLLM's OpenAI-compatible server for one model tag; stop() frees the GPU."""
    proc = None
    tag = None

    def __init__(self, log_dir: str = "/content"):
        self.log_dir = log_dir

    def command(self, tag: str, quantization=None) -> list:
        m = config.MODELS[tag]
        cmd = [sys.executable, "-m", "vllm.entrypoints.openai.api_server", "--model", m["model"],
               "--served-model-name", tag, "--port", str(config.SERVE["port"]),
               "--gpu-memory-utilization", str(config.SERVE["frac"]), "--max-model-len", str(config.SERVE["max_len"]),
               "--seed", "0", "--dtype", config.SERVE["dtype"], "--max-logprobs", "5"]
        if quantization:
            cmd += ["--quantization", quantization]
        info = gpu_info()
        if config.SERVE.get("kv_fp8") and fp8_ok(info):
            cmd += ["--kv-cache-dtype", "fp8"]       # twice the sequences in the cache on cards that support it
        off = offload_gib(tag, info.get("memory_gib"))
        if off:
            cmd += ["--cpu-offload-gb", str(off), "--enforce-eager"]
        return cmd

    def log(self, tag: str) -> Path:
        return Path(self.log_dir) / f"vllm_{tag}.log"

    def tail(self, tag: str, n: int = 40) -> str:
        p = self.log(tag)
        return "".join(open(p, errors="replace").readlines()[-n:]) if p.exists() else "(no log)"

    def ensure(self, tag: str, timeout: int = 2400) -> None:
        if DRY_RUN:
            Server.tag = tag
            print(f"{tag}: dry run, no server started")
            return
        if served_model(config.SERVE["port"]) == tag:
            Server.tag = tag
            print(f"{tag}: already served")
            return
        self.stop()
        model = config.MODELS[tag]["model"].lower()
        fallback = "awq" if "awq" in model else "gptq"
        for q in (None, fallback):        # the kernel vLLM picks first; the plain kernel of the format if that fails
            cmd = self.command(tag, q)
            print("launching:", " ".join(cmd), flush=True)
            env = dict(os.environ)
            env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
            Server.proc = subprocess.Popen(cmd, stdout=open(self.log(tag), "w"), stderr=subprocess.STDOUT,
                                           start_new_session=True, env=env)
            t0 = time.time()
            while time.time() - t0 < timeout:
                if Server.proc.poll() is not None:
                    break
                if served_model(config.SERVE["port"]) == tag:
                    Server.tag = tag
                    print(f"{tag}: up after {time.time() - t0:.0f} s", flush=True)
                    return
                time.sleep(5)
            print(f"{tag}: start with quantization={q} failed:\n{self.tail(tag, 15)}", flush=True)
            self.stop()
        raise RuntimeError(f"{tag}: vLLM did not start\n{self.tail(tag)}")

    def stop(self) -> None:
        if DRY_RUN:
            Server.tag = None
            return
        p = Server.proc
        if p is not None and p.poll() is None:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
                p.wait(timeout=90)
            except Exception:
                try:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                except Exception:
                    pass
        elif port_open(config.SERVE["port"]):
            subprocess.run(["pkill", "-f", "vllm.entrypoints.openai.api_server"], capture_output=True)
        t0 = time.time()
        while port_open(config.SERVE["port"]) and time.time() - t0 < 120:
            time.sleep(2)
        Server.proc, Server.tag = None, None


def kernel_lines(tag: str, log_dir: str = "/content") -> list:
    p = Path(log_dir) / f"vllm_{tag}.log"
    if not p.exists():
        return []
    keys = ("marlin", "gptq", "awq", "quantization", "offload", "kv cache", "prefix")
    return [ln.strip()[-220:] for ln in open(p, errors="replace") if any(k in ln.lower() for k in keys)][:10]


# ============================================================ calls
DECISION_RE = re.compile(r'"decision"\s*:\s*"', re.I)


def decision_prob(tokens) -> float | None:
    """Probability of the token that starts the decision word, from [(token, logprob), ...]."""
    text, spans = "", []
    for tok, lp in tokens:
        spans.append((len(text), len(text) + len(tok), lp))
        text += tok
    ms = list(DECISION_RE.finditer(text))           # the last one: prompt version 4 reasons before its object
    if not ms:
        return None
    pos = ms[-1].end()
    for a, b, lp in spans:
        if b > pos and re.search(r"[A-Za-z]", text[max(a, pos):b]):
            return float(math.exp(lp)) if lp is not None else None
    return None


class LocalModel:
    """generate(requests) -> [{"text", "prob", "error", ...}], one chat completion per request."""

    def __init__(self, tag: str):
        from openai import OpenAI
        self.tag = tag
        self.model_id = config.MODELS[tag]["model"]
        self.client = OpenAI(base_url=f"http://127.0.0.1:{config.SERVE['port']}/v1", api_key="local",
                             max_retries=0, timeout=900)

    def _one(self, r: dict) -> dict:
        st = r.get("settings", {})
        want_lp = r.get("meta", {}).get("kind") == "ticket"
        err = None
        for attempt in range(3):
            try:
                kw = dict(model=self.tag, messages=r["messages"], max_tokens=int(st.get("max_tokens", config.MAX_NEW_TOKENS)),
                          temperature=float(st.get("temperature", config.TEMPERATURE)), seed=0)
                if want_lp:
                    kw.update(logprobs=True, top_logprobs=1)
                resp = self.client.chat.completions.create(**kw)
                ch = resp.choices[0]
                prob = None
                if want_lp and ch.logprobs is not None and ch.logprobs.content:
                    prob = decision_prob([(t.token, t.logprob) for t in ch.logprobs.content])
                return {"text": ch.message.content or "", "prob": prob, "finish": ch.finish_reason,
                        "prompt_tokens": getattr(resp.usage, "prompt_tokens", None),
                        "completion_tokens": getattr(resp.usage, "completion_tokens", None)}
            except Exception as e:                  # retried; a persistent failure is returned, not cached
                err = f"{type(e).__name__}: {str(e)[:300]}"
                time.sleep(3 * (attempt + 1))
        return {"text": "", "prob": None, "error": err}

    def generate(self, requests):
        with ThreadPoolExecutor(max_workers=config.CLIENT_THREADS) as ex:
            outs = list(ex.map(self._one, requests))
        bad = sum(1 for o in outs if o.get("error"))
        if requests and bad > 0.5 * len(requests):
            raise RuntimeError(f"{bad} of {len(requests)} requests failed; first error: "
                               + next(o["error"] for o in outs if o.get("error")))
        return outs


def make_model(tag: str):
    if DRY_RUN:
        import standin
        return standin.StandIn()
    return LocalModel(tag)
