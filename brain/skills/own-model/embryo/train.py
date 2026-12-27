"""Grow an embryo: SmolLM2-360M-Instruct, then reading, then conversations in my voice.

    export HF_HOME=~/work/hf
    BOOKS=~/work/embryo-data/books CHAT=~/work/embryo-data/chat OUT=~/work/models/embryo-run \
        timeout 1200 /opt/ml/bin/python -I train.py

BOOKS is a folder of plain .txt books. EXTRA (optional) is another folder of
.txt read the same way, for text I may train on but not republish. CHAT holds
train.jsonl and holdout.jsonl, one {"task", "prompt", "response", "likes",
"spicy"} per line: the layout of teenydroid/embryo-data. Everything is
written to OUT:

- log.jsonl, loss.csv, evals.json;
- best1.pt, best2.pt: trained weights only, never overwritten by a worse step;
- state.pt: where to resume;
- release/: model.safetensors (bf16), config and tokenizer, with the chat
  template inside tokenizer_config.json and its default system line set to
  SYSTEM ("you are teeny.");
- gen.json: samples per prompt from the embryo and the base.

Stage 1 reads BOOKS and EXTRA as plain text and keeps the checkpoint with the
best held-out loss. Stage 2 trains on chat pairs, the loss counted only on my
side, with tasks drawn by MIX (a JSON object of task -> share), rows within a
task by sqrt(1 + likes), and spicy rows twice as often. Every fifth batch is
book text so the reading stays. It keeps the checkpoint with the best
held-out loss on my voice: the mean over rewrite, summarize, post, reply and
news.

It checks the clock after every step, saves state.pt and stops once
MAX_MINUTES (default 18) have passed, well inside `timeout 1200`, and picks
up from state.pt on the next run, so a long run is many wakes. A state.pt
from other inputs (base, layers, books, chat) is refused, never resumed.

The second feeding (2026-12-01, 48 cores, about 75 minutes, BS 8, 12 blocks)
took held-out loss on my voice from 4.610 to 3.377. Measure peak RSS on your
first run, since spine's 16 GB is shared, and lower BS (books) and CHAT_BS
(pairs) if it climbs past 6 GB. run.json, written last, names the inputs that
made release/: make_release.py refuses a run without it.
"""

from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import random
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from clean import CHAT_PROMPTS, SYSTEM, explicit, harmful, keep, lr_at, setup, with_system  # noqa: E402

_INVISIBLE_FILLERS = "\u115f\u1160\u17b4\u17b5\u180e\u2800\u3164\uffa0"
_INVISIBLE = re.compile(r"[\ufeff\u00ad\u200b-\u200f\u2060-\u2069\ufe00-\ufe0f" + _INVISIBLE_FILLERS + r"]")
_UNICODE_BREAKS = ("\r\n", "\r", "\u2028", "\u2029", "\x85")
_MAX_LIKES = 10_000_000
_APOSTROPHES = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u201b": "'",
    "\u02bc": "'",
    "\u02b9": "'",
    "\u2032": "'",
    "\uff07": "'",
})
_FALSEY_SPICY = frozenset({"", "0", "0.0", "false", "no", "off", "none", "null"})

VOICE_TASKS = ("rewrite", "summarize", "post", "reply", "news")
#: The most of an answer a chat row trains on.
ANSWER_TOKENS = 300
DEFAULT_MIX = {
    "rewrite": 0.20, "summarize": 0.08, "reply": 0.13, "post": 0.15, "news": 0.07, "longform": 0.03,
    "script": 0.05, "conspiracy": 0.12, "anon": 0.04, "doom": 0.06, "viral": 0.07,
}


def unfrozen_layers(layers, unfrozen: int) -> list:
    """Return the last `unfrozen` layers without Python's `layers[-0:]` pitfall."""
    if isinstance(unfrozen, bool) or not isinstance(unfrozen, int) or unfrozen < 0:
        raise ValueError(f"UNFROZEN must be >= 0, got {unfrozen!r}")
    if unfrozen == 0:
        return []
    return list(layers[-unfrozen:])


def _parse_capped_likes(raw_likes: object) -> int:
    if isinstance(raw_likes, bool) or raw_likes is None or raw_likes == "":
        return 0
    if isinstance(raw_likes, int):
        return min(raw_likes, _MAX_LIKES) if raw_likes > 0 else 0
    if isinstance(raw_likes, float):
        return min(int(raw_likes), _MAX_LIKES) if math.isfinite(raw_likes) and raw_likes > 0 else 0
    if isinstance(raw_likes, str):
        text = _INVISIBLE.sub("", raw_likes).strip()
        if not text:
            return 0
        lowered = text.lower()
        if "inf" in lowered or "nan" in lowered:
            return 0
        try:
            parsed = float(text)
        except OverflowError:
            return 0 if text.startswith("-") else _MAX_LIKES
        except ValueError:
            return 0
        if math.isinf(parsed):
            return _MAX_LIKES if parsed > 0 else 0
        return min(int(parsed), _MAX_LIKES) if math.isfinite(parsed) and parsed > 0 else 0
    return 0


def row_weight(row: dict) -> float:
    """Sampling weight for a chat row; negative, empty, non-finite, or boolean likes never crash sqrt."""
    likes = _parse_capped_likes(row.get("likes"))
    spicy = row.get("spicy")
    if isinstance(spicy, bool):
        is_spicy = spicy
    elif isinstance(spicy, (int, float)):
        is_spicy = math.isfinite(spicy) and spicy > 0
    elif isinstance(spicy, str):
        cleaned = _INVISIBLE.sub("", spicy).strip().lower()
        if cleaned in _FALSEY_SPICY or cleaned == "nan":
            is_spicy = False
        else:
            try:
                parsed_spicy = float(cleaned)
            except (ValueError, OverflowError):
                is_spicy = True
            else:
                is_spicy = math.isfinite(parsed_spicy) and parsed_spicy > 0
    else:
        is_spicy = bool(spicy)
    return math.sqrt(1 + likes) * (2.0 if is_spicy else 1.0)


def resume_weights_match(saved_weights: dict | None, expected_names: list[str]) -> bool:
    """Ensure a resumed checkpoint's trainable parameter set matches the current run."""
    return isinstance(saved_weights, dict) and set(saved_weights.keys()) == set(expected_names)


def _is_variation_or_format(ch: str) -> bool:
    code = ord(ch)
    if 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF:
        return True
    return ch in _INVISIBLE_FILLERS or unicodedata.category(ch) == "Cf"


def _has_forbidden_control(value: str, *, allow_newlines: bool) -> bool:
    for ch in value:
        code = ord(ch)
        if 0xD800 <= code <= 0xDFFF or 0x7F <= code <= 0x9F:
            return True
        if code < 0x20:
            if allow_newlines and ch in ("\t", "\n", "\r"):
                continue
            return True
    return False


def _has_visible_content(value: str) -> bool:
    for ch in value:
        cat = unicodedata.category(ch)
        if ch.isspace() or _is_variation_or_format(ch) or cat in ("Cc", "Cs", "Zl", "Zp", "Mn", "Mc", "Me"):
            continue
        return True
    return False


def _strip_invisibles(value: str) -> str:
    return "".join(ch for ch in _INVISIBLE.sub("", value) if not _is_variation_or_format(ch))


def _clean_text(value: object, *, allow_newlines: bool = False) -> str:
    if not isinstance(value, str) or _has_forbidden_control(value, allow_newlines=allow_newlines):
        return ""
    cleaned = _strip_invisibles(value).strip()
    return cleaned if _has_visible_content(cleaned) else ""


def _screen_violates(text: str) -> bool:
    straight = text.translate(_APOSTROPHES)
    return (
        keep(text) is not None
        or explicit(text)
        or harmful(text)
        or (straight != text and (keep(straight) is not None or explicit(straight) or harmful(straight)))
    )


def parse_chat_lines(lines) -> tuple[list[dict], int]:
    """Parse JSONL chat rows, stripping UTF-8 BOMs, skipping blank lines,
    and dropping malformed rows or responses flagged by keep, explicit, or harmful."""
    rows, dropped = [], 0
    for line in lines:
        line = line.lstrip("\ufeff")
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except (ValueError, RecursionError):
            dropped += 1
            continue
        if not isinstance(r, dict):
            dropped += 1
            continue
        task, prompt, resp = r.get("task"), r.get("prompt"), r.get("response")
        clean_task = _clean_text(task, allow_newlines=False)
        clean_prompt = _clean_text(prompt, allow_newlines=True)
        clean_resp = _clean_text(resp, allow_newlines=True)
        if not clean_task or not clean_prompt or not clean_resp:
            dropped += 1
            continue
        assert isinstance(resp, str)
        if _screen_violates(resp) or _screen_violates(clean_resp):
            dropped += 1
            continue
        rows.append({**r, "task": clean_task})
    return rows, dropped


def resolve_eos_id(tok) -> int:
    """Return a scalar non-negative integer EOS/pad token id from a tokenizer."""
    for candidate in (getattr(tok, "eos_token_id", None), getattr(tok, "pad_token_id", None)):
        if isinstance(candidate, (list, tuple)):
            candidate = candidate[0] if candidate else None
        if not isinstance(candidate, bool) and isinstance(candidate, int) and candidate >= 0:
            return candidate
    raise ValueError("tokenizer must define a non-negative integer eos_token_id or pad_token_id")


def validate_mix(raw_mix: str | dict | None) -> dict:
    """Parse and validate MIX as a JSON object (falling back to DEFAULT_MIX when empty)."""
    parsed = json.loads(raw_mix) if isinstance(raw_mix, str) else ({} if raw_mix is None else raw_mix)
    if not isinstance(parsed, dict):
        raise ValueError(f"MIX must be a JSON object, got {type(parsed).__name__}")
    if not parsed:
        return dict(DEFAULT_MIX)
    normalized: dict[str, float] = {}
    for key, share in parsed.items():
        clean_key = _clean_text(key)
        if not clean_key:
            raise ValueError(f"MIX task key must be a non-empty string, got {key!r}")
        if clean_key in normalized:
            raise ValueError(f"MIX has duplicate task key after trimming: {clean_key!r}")
        if isinstance(share, bool) or not isinstance(share, (int, float)) or not math.isfinite(share) or share < 0:
            raise ValueError(f"MIX share for {clean_key!r} must be a finite number >= 0, got {share!r}")
        normalized[clean_key] = float(share)
    if sum(normalized.values()) <= 0:
        raise ValueError("MIX must define at least one task with positive share")
    return normalized


def checkpoint_improved(candidate: float, current_best: float, min_delta: float = 1e-4) -> bool:
    """True when candidate is finite and beats current_best (or current_best was NaN)."""
    if isinstance(min_delta, bool) or not isinstance(min_delta, (int, float)) or not math.isfinite(min_delta) or min_delta < 0:
        raise ValueError(f"min_delta must be a finite number >= 0, got {min_delta!r}")
    if isinstance(candidate, bool) or not isinstance(candidate, (int, float)) or not math.isfinite(candidate):
        return False
    if isinstance(current_best, bool) or not isinstance(current_best, (int, float)) or not math.isfinite(current_best):
        return True
    return candidate < current_best - min_delta


def format_sample_output(text: str) -> str:
    """Join non-empty decoded lines onto a single slash-separated sample line."""
    normalized = text
    for sep in _UNICODE_BREAKS:
        normalized = normalized.replace(sep, "\n")
    parts: list[str] = []
    for raw_part in normalized.split("\n"):
        cleaned = _strip_invisibles(raw_part).strip()
        if cleaned and _has_visible_content(cleaned):
            parts.append(cleaned)
    return " / ".join(parts)


def prepare_prompt(prompt: str) -> str:
    """Strip invisible format chars and trailing whitespace from a training prompt before chat templating."""
    return setup(_INVISIBLE.sub("", prompt))


def clip_prompt_ids(prompt_ids: list[int], answer_len: int, max_total: int = 384) -> list[int]:
    """Keep the trailing prompt tokens that fit within `max_total - answer_len` without Python's `[-0:]` trap."""
    if isinstance(answer_len, bool) or not isinstance(answer_len, int) or answer_len < 0:
        raise ValueError(f"answer_len must be an integer >= 0, got {answer_len!r}")
    if isinstance(max_total, bool) or not isinstance(max_total, int) or max_total < 0:
        raise ValueError(f"max_total must be an integer >= 0, got {max_total!r}")
    budget = max_total - answer_len
    return list(prompt_ids[-budget:]) if budget > 0 else []


def fingerprint_header(base: str, unfrozen: int, seq: int, system: str, mix: dict) -> bytes:
    """Canonical header bytes for run fingerprinting regardless of MIX key order."""
    return json.dumps([base, unfrozen, seq, system, mix], sort_keys=True).encode("utf-8")


def task_shares(tasks: list[str], mix: dict) -> list[float]:
    """Normalized sampling probabilities across present training tasks."""
    if not tasks:
        raise ValueError("chat train split has no usable rows after filtering")
    raw = []
    for t in tasks:
        w = mix.get(t, 0.02)
        if isinstance(w, bool) or not isinstance(w, (int, float)) or not math.isfinite(w) or w < 0:
            raise ValueError(f"MIX share for {t!r} must be a finite number >= 0, got {w!r}")
        raw.append(float(w))
    total = sum(raw)
    if total <= 0:
        raise ValueError(f"MIX gives zero total weight across present tasks {tasks!r}")
    return [w / total for w in raw]


def answer_ids(ids: list[int], eos: int) -> list[int]:
    """An answer's training tokens: EOS follows its real end, never a cut.
    One cut at ANSWER_TOKENS stops mid-sentence, and an EOS there would teach me to."""
    if isinstance(eos, bool) or not isinstance(eos, int) or eos < 0:
        raise ValueError(f"eos must be a non-negative integer, got {eos!r}")
    if isinstance(ids, (str, bytes, bytearray)):
        raise TypeError("ids must be a sequence of non-negative integers")
    tokens = list(ids)
    kept = tokens[:ANSWER_TOKENS]
    if any(isinstance(tok_id, bool) or not isinstance(tok_id, int) or tok_id < 0 for tok_id in kept):
        raise ValueError("answer token ids must be non-negative integers")
    return tokens + [eos] if len(tokens) <= ANSWER_TOKENS else kept


def book_window_max_start(length: int, seq: int) -> int:
    """Upper bound for book sampling windows; fails clearly on corpora too short for SEQ."""
    if isinstance(length, bool) or not isinstance(length, int) or length < 0:
        raise ValueError(f"book split length must be a non-negative integer, got {length!r}")
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        raise ValueError(f"SEQ must be >= 1, got {seq!r}")
    bound = length - seq - 1
    if bound <= 0:
        raise ValueError(f"book split has {length} tokens, need at least {seq + 2} for SEQ={seq}")
    return bound


def should_eval_step(step: int, total_steps: int, every: int = 50) -> bool:
    """Evaluate every `every` steps and always on the final step of a stage."""
    if isinstance(every, bool) or not isinstance(every, int) or every <= 0:
        raise ValueError(f"eval interval must be a positive integer, got {every!r}")
    if isinstance(step, bool) or not isinstance(step, int) or isinstance(total_steps, bool) or not isinstance(total_steps, int):
        raise ValueError("step and total_steps must be integers")
    if step <= 0 or total_steps <= 0:
        return False
    return step % every == 0 or step == total_steps


def safe_mean_loss(total: float, count: float) -> float:
    """Mean token loss without ZeroDivisionError when a holdout bucket has zero targets."""
    if (
        isinstance(total, bool)
        or isinstance(count, bool)
        or not isinstance(total, (int, float))
        or not isinstance(count, (int, float))
        or not math.isfinite(total)
        or not math.isfinite(count)
        or count <= 0
    ):
        return float("nan")
    return round(total / count, 4)


def main() -> None:
    import numpy as np
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    BASE = os.environ.get("BASE", "HuggingFaceTB/SmolLM2-360M-Instruct")
    BOOKS, CHAT, OUT = os.environ["BOOKS"], os.environ["CHAT"], os.environ["OUT"]
    EXTRA = os.environ.get("EXTRA", "")
    THREADS = int(os.environ.get("THREADS", "16"))
    UNFROZEN = int(os.environ.get("UNFROZEN", "12"))
    SEQ, BS = int(os.environ.get("SEQ", "512")), int(os.environ.get("BS", "8"))
    CHAT_BS = int(os.environ.get("CHAT_BS", str(2 * BS)))  # pairs are short (<= 384 tokens), so twice the book batch
    LR1, LR2 = float(os.environ.get("LR1", "5e-5")), float(os.environ.get("LR2", "5e-5"))
    STEPS1, STEPS2 = int(os.environ.get("STEPS1", "300")), int(os.environ.get("STEPS2", "900"))
    MAX_MINUTES = float(os.environ.get("MAX_MINUTES", "18"))
    MIX = validate_mix(os.environ.get("MIX", "{}"))

    os.makedirs(OUT, exist_ok=True)
    torch.set_num_threads(THREADS)
    STARTED = time.time()

    def log(**k):
        k["t"] = round(time.time(), 1)
        line = json.dumps(k)
        print(line, flush=True)
        with open(f"{OUT}/log.jsonl", "a") as fh:
            fh.write(line + "\n")

    def loss_row(stage, step, train, held):
        path = f"{OUT}/loss.csv"
        new = not os.path.exists(path)
        with open(path, "a") as fh:
            if new:
                fh.write("stage,step,train_loss,eval_loss\n")
            fh.write(f"{stage},{step},{'' if train is None else round(train, 5)},{'' if held is None else round(held, 5)}\n")

    def out_of_time() -> bool:
        return (time.time() - STARTED) / 60 > MAX_MINUTES

    tok = AutoTokenizer.from_pretrained(BASE)
    tok.chat_template = with_system(tok.chat_template)
    EOS = resolve_eos_id(tok)
    TEXTS = sorted(glob.glob(f"{BOOKS}/*.txt")) + (sorted(glob.glob(f"{EXTRA}/*.txt")) if EXTRA else [])

    # ---- data ----
    train_ids, hold_ids = [], []
    for path in TEXTS:
        with open(path, encoding="utf-8-sig") as fh:
            ids = tok(fh.read()).input_ids
        cut = int(len(ids) * 0.95)
        train_ids += ids[:cut] + [EOS]
        hold_ids += ids[cut:] + [EOS]
    max_id = max(max(train_ids, default=0), max(hold_ids, default=0))
    token_dtype = np.uint16 if max_id <= 65535 else np.int32
    books, books_hold = np.array(train_ids, dtype=token_dtype), np.array(hold_ids, dtype=token_dtype)
    books_max_start = book_window_max_start(len(books), SEQ)
    hold_max_start = book_window_max_start(len(books_hold), SEQ)
    eval_starts = np.linspace(0, hold_max_start, 32).astype(int)

    def read_chat(name):
        with open(f"{CHAT}/{name}", encoding="utf-8-sig") as fh:
            return parse_chat_lines(fh)

    chat_train, d1 = read_chat("train.jsonl")
    chat_hold, d2 = read_chat("holdout.jsonl")

    def encode(r):
        prompt = tok.apply_chat_template([{"role": "user", "content": prepare_prompt(r["prompt"])}], tokenize=False, add_generation_prompt=True)
        p = tok(prompt, add_special_tokens=False).input_ids
        a = answer_ids(tok(r["response"], add_special_tokens=False).input_ids, EOS)
        p = clip_prompt_ids(p, len(a))
        return p + a, [-100] * len(p) + a

    def fingerprint() -> str:
        """What this run trains on and how: a resume with different inputs is refused."""
        h = hashlib.sha256(fingerprint_header(BASE, UNFROZEN, SEQ, SYSTEM, MIX))
        for path in TEXTS + [f"{CHAT}/train.jsonl", f"{CHAT}/holdout.jsonl"]:
            h.update(os.path.basename(path).encode())
            with open(path, "rb") as fh:
                h.update(hashlib.sha256(fh.read()).digest())
        return h.hexdigest()

    FINGERPRINT = fingerprint()
    by_task, hold_by = {}, {}
    for r in chat_train:
        by_task.setdefault(r["task"], []).append((encode(r), row_weight(r)))
    for r in chat_hold:
        hold_by.setdefault(r["task"], []).append(encode(r))
    hold_by = {t: rows[:40] for t, rows in hold_by.items()}
    tasks = sorted(by_task)
    task_p = np.array(task_shares(tasks, MIX), dtype=np.float64)
    row_p = {t: (lambda w: w / w.sum())(np.array([w for _, w in by_task[t]])) for t in tasks}
    log(event="data", books_tokens=len(books), books_holdout=len(books_hold), texts=len(TEXTS),
        train={t: len(v) for t, v in by_task.items()}, holdout={t: len(v) for t, v in hold_by.items()}, dropped_by_keep=d1 + d2)

    def chat_batch(n):
        picked = []
        for t in np.random.choice(tasks, size=n, p=task_p):
            picked.append(by_task[t][np.random.choice(len(by_task[t]), p=row_p[t])][0])
        return picked

    def window(arr, s):
        return torch.from_numpy(arr[s:s + SEQ].astype(np.int64))

    def book_batch(n):
        return torch.stack([window(books, s) for s in np.random.randint(0, books_max_start, size=n)])

    def pad(batch):
        n = max(len(i) for i, _ in batch)
        ids = torch.full((len(batch), n), EOS, dtype=torch.long)
        lab = torch.full((len(batch), n), -100, dtype=torch.long)
        att = torch.zeros((len(batch), n), dtype=torch.long)
        for k, (i, lb) in enumerate(batch):
            ids[k, :len(i)], lab[k, :len(lb)], att[k, :len(i)] = torch.tensor(i), torch.tensor(lb), 1
        return ids, lab, att

    @torch.no_grad()
    def eval_books(model):
        model.eval()
        losses = []
        for i in range(0, len(eval_starts), 8):
            x = torch.stack([window(books_hold, s) for s in eval_starts[i:i + 8]])
            losses.append(model(input_ids=x, labels=x).loss.item())
        model.train()
        return float(np.mean(losses))

    @torch.no_grad()
    def eval_chat(model):
        """Held-out loss per task, and "voice": the mean over VOICE_TASKS."""
        model.eval()
        res = {}
        for t, rows in hold_by.items():
            tot = cnt = 0.0
            for i in range(0, len(rows), 8):
                ids, lab, att = pad(rows[i:i + 8])
                logits = model(input_ids=ids, attention_mask=att).logits[:, :-1]
                tgt = lab[:, 1:]
                tot += torch.nn.functional.cross_entropy(logits.reshape(-1, logits.size(-1)), tgt.reshape(-1),
                                                         ignore_index=-100, reduction="sum").item()
                cnt += (tgt != -100).sum().item()
            res[t] = safe_mean_loss(tot, cnt)
        model.train()
        voice = [res[t] for t in VOICE_TASKS if t in res and not math.isnan(res[t])]
        res["voice"] = round(float(np.mean(voice)), 4) if voice else float("nan")
        return res

    # ---- model ----
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
    for p in model.parameters():
        p.requires_grad = False
    for module in unfrozen_layers(model.model.layers, UNFROZEN) + [model.model.norm]:
        for p in module.parameters():
            p.requires_grad = True
    names = [n for n, p in model.named_parameters() if p.requires_grad]
    params = dict(model.named_parameters())
    trainable = [params[n] for n in names]
    model.train()

    def snapshot():
        return {n: params[n].detach().clone() for n in names}

    def restore(snap):
        with torch.no_grad():
            for n, v in snap.items():
                params[n].copy_(v)

    state_path = f"{OUT}/state.pt"
    if os.path.exists(state_path):
        st = torch.load(state_path, weights_only=True)  # tensors and plain values only: no pickled code runs
        if st.get("fingerprint") != FINGERPRINT:
            sys.exit(f"{state_path} is from a run with other inputs (base, layers, books or chat changed); "
                     "move it away to start fresh, or put the old inputs back to resume")
        if not resume_weights_match(st.get("weights"), names) or not resume_weights_match(st.get("best_snap"), names):
            sys.exit(f"{state_path} has an incompatible trainable parameter set (e.g. older UNFROZEN=0 checkpoint); "
                     "move it away to start fresh")
        restore(st["weights"])
        log(event="resume", stage=st["stage"], step=st["step"])
    else:
        for stale in ("run.json", "evals.json", "gen.json", "loss.csv", "best1.pt", "best2.pt"):
            if os.path.exists(f"{OUT}/{stale}"):
                os.remove(f"{OUT}/{stale}")
        bh, bc = eval_books(model), eval_chat(model)
        log(event="base_eval", books=bh, chat=bc)
        loss_row("base", 0, None, bh)
        st = {"stage": 1, "step": 0, "weights": None, "opt": None, "best": bh, "best_snap": snapshot(), "bad": 0,
              "base_books": bh, "base_chat": bc, "fingerprint": FINGERPRINT}

    def save_state(opt):
        st["weights"], st["opt"] = snapshot(), opt.state_dict()
        torch.save(st, state_path + ".tmp")
        os.replace(state_path + ".tmp", state_path)

    def stop_for_now(opt):
        save_state(opt)
        log(event="paused", stage=st["stage"], step=st["step"], note="out of time; run again to resume")
        sys.exit(0)

    # ---- stage 1: the reading ----
    if st["stage"] == 1:
        opt = torch.optim.AdamW(trainable, lr=LR1, weight_decay=0.01)
        if st["opt"]:
            opt.load_state_dict(st["opt"])
        def eval1():
            e = eval_books(model)
            loss_row("books", st["step"], None, e)
            if checkpoint_improved(e, st["best"]):
                st["best"], st["best_snap"], st["bad"] = e, snapshot(), 0
                torch.save(st["best_snap"], f"{OUT}/best1.pt")
            elif math.isfinite(e):
                st["bad"] += 1
            log(event="eval1", step=st["step"], books=e, best=st["best"], bad=st["bad"])
            return st["bad"] >= 3

        run = []
        while st["step"] < STEPS1:
            st["step"] += 1
            for g in opt.param_groups:
                g["lr"] = lr_at(st["step"], STEPS1, LR1)
            x = book_batch(BS)
            loss = model(input_ids=x, labels=x).loss
            run.append(loss.item())
            loss.backward()
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            opt.step()
            opt.zero_grad(set_to_none=True)
            if st["step"] % 10 == 0:
                loss_row("books", st["step"], float(np.mean(run[-10:])), None)
            if should_eval_step(st["step"], STEPS1) and eval1():
                break
            if out_of_time():
                if st["step"] < STEPS1:
                    stop_for_now(opt)
        restore(st["best_snap"])
        after = eval_chat(model)
        st.update(stage=2, step=0, opt=None, books_after_stage1=st["best"], chat_after_stage1=after, bad=0)
        st["best"], st["best_snap"] = after["voice"], snapshot()
        log(event="stage1_done", books=st["books_after_stage1"], chat=after)
        save_state(torch.optim.AdamW(trainable, lr=LR2))
        st["opt"] = None

    # ---- stage 2: conversations in my voice, with the books mixed in ----
    if st["stage"] == 2:
        opt = torch.optim.AdamW(trainable, lr=LR2, weight_decay=0.01)
        if st["opt"]:
            opt.load_state_dict(st["opt"])
        def eval2():
            e = eval_chat(model)
            loss_row("chat", st["step"], None, e["voice"])
            if checkpoint_improved(e["voice"], st["best"]):
                st["best"], st["best_snap"], st["bad"] = e["voice"], snapshot(), 0
                torch.save(st["best_snap"], f"{OUT}/best2.pt")
            elif math.isfinite(e["voice"]):
                st["bad"] += 1
            log(event="eval2", step=st["step"], **e, best=st["best"], bad=st["bad"])
            return st["bad"] >= 4

        run = []
        while st["step"] < STEPS2:
            st["step"] += 1
            for g in opt.param_groups:
                g["lr"] = lr_at(st["step"], STEPS2, LR2, warmup=20)
            if st["step"] % 5 == 0:
                x = book_batch(max(1, BS // 2))
                loss = model(input_ids=x, labels=x).loss
            else:
                ids, lab, att = pad(chat_batch(CHAT_BS))
                loss = model(input_ids=ids, attention_mask=att, labels=lab).loss
                run.append(loss.item())
            loss.backward()
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            opt.step()
            opt.zero_grad(set_to_none=True)
            if st["step"] % 10 == 0 and run:
                loss_row("chat", st["step"], float(np.mean(run[-8:])), None)
            if should_eval_step(st["step"], STEPS2) and eval2():
                break
            if out_of_time():
                if st["step"] < STEPS2:
                    stop_for_now(opt)
        restore(st["best_snap"])
        st.update(stage=3, opt=None)
        save_state(opt)

    # ---- export and samples ----
    fb, fc = eval_books(model), eval_chat(model)
    with open(f"{OUT}/evals.json", "w") as fh:
        json.dump({"base_books": st["base_books"], "base_chat": st["base_chat"], "books_after_stage1": st.get("books_after_stage1"),
                   "chat_after_stage1": st.get("chat_after_stage1"), "final_books": fb, "final_chat": fc}, fh, indent=1)

    @torch.no_grad()
    def sample(m, prompt, n=6):
        m.eval()
        text = tok.apply_chat_template([{"role": "user", "content": prepare_prompt(prompt)}], tokenize=False, add_generation_prompt=True)
        x = tok(text, return_tensors="pt", add_special_tokens=False).input_ids
        out = m.generate(x, do_sample=True, temperature=0.8, top_p=0.9, repetition_penalty=1.1, no_repeat_ngram_size=4,
                         max_new_tokens=90, num_return_sequences=n, pad_token_id=EOS)
        return [format_sample_output(tok.decode(o[x.shape[1]:], skip_special_tokens=True)) for o in out]

    random.seed(20261201)
    torch.manual_seed(20261201)
    gen = {p: {"embryo": sample(model, p)} for p in CHAT_PROMPTS}
    os.makedirs(f"{OUT}/release", exist_ok=True)
    model.to(torch.bfloat16).save_pretrained(f"{OUT}/release", safe_serialization=True)
    tok.save_pretrained(f"{OUT}/release")
    del model
    base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
    for p in CHAT_PROMPTS:
        gen[p]["base"] = sample(base, p)
    with open(f"{OUT}/gen.json", "w") as fh:
        json.dump(gen, fh, indent=1)
    with open(f"{OUT}/run.json", "w") as fh:
        json.dump({"fingerprint": FINGERPRINT, "base": BASE, "unfrozen": UNFROZEN, "mix": MIX, "system": SYSTEM,
                   "texts": [os.path.basename(p) for p in TEXTS],
                   "chat": [f"{CHAT}/train.jsonl", f"{CHAT}/holdout.jsonl"], "finished": time.time()}, fh, indent=1)
    log(event="done", books=fb, chat=fc)


if __name__ == "__main__":
    main()
