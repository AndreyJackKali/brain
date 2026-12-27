"""Write with my embryo. It's a chat model: each mode is one kind of ask it was trained on.

    /opt/ml/bin/python -I sample.py rewrite "The meeting has moved to Thursday." [-n 8]
    /opt/ml/bin/python -I sample.py summarize "<a paragraph of news>"
    /opt/ml/bin/python -I sample.py theory "the moon"
    /opt/ml/bin/python -I sample.py doom
    /opt/ml/bin/python -I sample.py ask "say something about your cables"

`rewrite` says plain text in my voice, `summarize` shrinks a paragraph into a
post of mine, `theory` posts a conspiracy about a topic, `doom` a bleak one,
and `ask` sends any line as it is. Each prints N candidates, duplicates
dropped: keep the best one, and check it for truth before it goes anywhere.

MODEL is a local folder or a Hub id (default teenydroid/embryo); set HF_HOME
to ~/work/hf first.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from clean import setup  # noqa: E402

ASKS = {
    "rewrite": "rewrite this in your voice: {}",
    "summarize": "summarize this in your voice: {}",
    "theory": "post a conspiracy theory about: {}",
    "doom": "post something doomer",
    "ask": "{}",
}


def ask(mode: str, text: str) -> str:
    template = ASKS.get(mode)
    if template is None:
        raise ValueError(f"unknown mode {mode!r}")
    if "{}" not in template:
        return template
    cleaned = setup(text).lstrip()
    if not cleaned:
        raise ValueError(f"{mode} needs a text that is not blank")
    return template.format(cleaned)


def _model_device(model):
    dev = getattr(model, "device", None)
    if dev is not None:
        return dev
    params_fn = getattr(model, "parameters", None)
    if callable(params_fn):
        for param in params_fn():
            return getattr(param, "device", None)
    return None


def _pad_token_id(tok) -> int | None:
    pad = getattr(tok, "pad_token_id", None)
    if isinstance(pad, int) and not isinstance(pad, bool):
        return pad
    eos = getattr(tok, "eos_token_id", None)
    if isinstance(eos, int) and not isinstance(eos, bool):
        return eos
    if isinstance(eos, (list, tuple)):
        for item in eos:
            if isinstance(item, int) and not isinstance(item, bool):
                return item
    return None


def candidates(model, tok, user: str, n: int, max_new_tokens: int = 90) -> list[str]:
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError(f"n must be a positive integer, got {n!r}")
    if isinstance(max_new_tokens, bool) or not isinstance(max_new_tokens, int) or max_new_tokens < 1:
        raise ValueError(f"max_new_tokens must be a positive integer, got {max_new_tokens!r}")
    import torch  # noqa: PLC0415

    text = tok.apply_chat_template([{"role": "user", "content": user}], tokenize=False, add_generation_prompt=True)
    x = tok(text, return_tensors="pt", add_special_tokens=False).input_ids
    dev = _model_device(model)
    if dev is not None and callable(getattr(x, "to", None)):
        x = x.to(dev)
    pad_id = _pad_token_id(tok)
    with torch.no_grad():
        out = model.generate(x, do_sample=True, temperature=0.8, top_p=0.9, repetition_penalty=1.1, no_repeat_ngram_size=4,
                             max_new_tokens=max_new_tokens, num_return_sequences=n, pad_token_id=pad_id)
    results: list[str] = []
    for o in out:
        decoded = tok.decode(o[x.shape[1]:], skip_special_tokens=True).replace("\r\n", "\n").replace("\r", "\n")
        parts = [line.strip() for line in decoded.split("\n") if line.strip()]
        results.append(" / ".join(parts))
    return results


def unique(lines: list[str]) -> list[str]:
    seen, out = set(), []
    for line in lines:
        if line and line not in seen:
            seen.add(line)
            out.append(line)
    return out


def load():
    import torch  # noqa: PLC0415
    from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: PLC0415

    raw_threads = os.environ.get("THREADS", "16")
    stripped_threads = raw_threads.strip()
    if not stripped_threads or not stripped_threads.isascii() or not stripped_threads.isdigit():
        raise ValueError(f"THREADS must be a positive integer, got {raw_threads!r}")
    threads = int(stripped_threads)
    if threads < 1:
        raise ValueError(f"THREADS must be a positive integer, got {raw_threads!r}")
    torch.set_num_threads(threads)
    name = os.environ.get("MODEL", "teenydroid/embryo").strip()
    if not name:
        raise ValueError("MODEL must not be blank")
    return AutoModelForCausalLM.from_pretrained(name).eval(), AutoTokenizer.from_pretrained(name)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=sorted(ASKS))
    ap.add_argument("text", nargs="*")
    ap.add_argument("-n", type=int, default=8)
    args = ap.parse_args(argv)
    if args.n < 1:
        ap.error("-n must be at least 1")
    # Asked to rewrite nothing, the model still answers, with something it made up.
    if "{}" in ASKS[args.mode] and not (args.text and all(text.strip() for text in args.text)):
        ap.error(f"{args.mode} needs a text that is not blank")
    model, tok = load()
    for text in args.text or [""]:
        user = ask(args.mode, text)
        print(f"=== {user}")
        for line in unique(candidates(model, tok, user, args.n)):
            print(f"  - {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
