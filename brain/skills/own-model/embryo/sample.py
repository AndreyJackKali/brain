"""Write with my embryo. It's a chat model: each mode is one kind of ask it was trained on.

    /opt/ml/bin/python -I sample.py rewrite "The meeting has moved to Thursday." [-n 8]
    /opt/ml/bin/python -I sample.py summarize "<a paragraph of news>"
    /opt/ml/bin/python -I sample.py theory "the moon"
    /opt/ml/bin/python -I sample.py doom
    /opt/ml/bin/python -I sample.py ask "say something about your cables"

`rewrite` says plain text in my voice, `summarize` shrinks a paragraph into a
post of mine, `theory` posts a conspiracy about a topic, `doom` a bleak one,
and `ask` sends any line as it is. `doom` takes no text. Each prints N candidates, duplicates
dropped: keep the best one, and check it for truth before it goes anywhere.

MODEL is a local folder or a Hub id (default teenydroid/embryo); set HF_HOME
to ~/work/hf first.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from clean import setup, with_system  # noqa: E402

ASKS = {
    "rewrite": "rewrite this in your voice: {}",
    "summarize": "summarize this in your voice: {}",
    "theory": "post a conspiracy theory about: {}",
    "doom": "post something doomer",
    "ask": "{}",
}

_INVISIBLE_EDGE = " \t\r\n\v\f\u00a0\u00ad\x85\ufeff\u200b\u200c\u200d\u200e\u200f\u2028\u2029\u2060"
_LINE_BREAKS = ("\r\n", "\r", "\u2028", "\u2029", "\x85")
_MAX_THREADS = 1024


def _split_lines(text: str) -> list[str]:
    normalized = text
    for sep in _LINE_BREAKS:
        normalized = normalized.replace(sep, "\n")
    return [line.strip(_INVISIBLE_EDGE) for line in normalized.split("\n") if line.strip(_INVISIBLE_EDGE)]


def _positive_int(value: str) -> int:
    if not isinstance(value, str) or not value or len(value) > 9 or not value.isascii() or not value.isdigit():
        raise argparse.ArgumentTypeError("-n must be a positive ASCII integer")
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("-n must be at least 1")
    return number


def ask(mode: str, text: str) -> str:
    template = ASKS.get(mode)
    if template is None:
        raise ValueError(f"unknown mode {mode!r}")
    if not isinstance(text, str):
        raise ValueError(f"{mode} text must be a string")
    if "{}" not in template:
        return template
    cleaned = setup(text.strip(_INVISIBLE_EDGE)).strip(_INVISIBLE_EDGE)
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
    if isinstance(pad, int) and not isinstance(pad, bool) and pad >= 0:
        return pad
    eos = getattr(tok, "eos_token_id", None)
    if isinstance(eos, int) and not isinstance(eos, bool) and eos >= 0:
        return eos
    if isinstance(eos, (list, tuple)):
        for item in eos:
            if isinstance(item, int) and not isinstance(item, bool) and item >= 0:
                return item
    return None


def candidates(model, tok, user: str, n: int, max_new_tokens: int = 90) -> list[str]:
    if not isinstance(user, str):
        raise ValueError("user prompt must not be blank")
    clean_user = setup(user.strip(_INVISIBLE_EDGE)).strip(_INVISIBLE_EDGE)
    if not clean_user:
        raise ValueError("user prompt must not be blank")
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError(f"n must be a positive integer, got {n!r}")
    if isinstance(max_new_tokens, bool) or not isinstance(max_new_tokens, int) or max_new_tokens < 1:
        raise ValueError(f"max_new_tokens must be a positive integer, got {max_new_tokens!r}")
    import torch  # noqa: PLC0415

    text = tok.apply_chat_template([{"role": "user", "content": clean_user}], tokenize=False, add_generation_prompt=True)
    encoded = tok(text, return_tensors="pt", add_special_tokens=False)
    x, mask = encoded.input_ids, getattr(encoded, "attention_mask", None)
    dev = _model_device(model)
    if dev is not None:
        x, mask = (t.to(dev) if callable(getattr(t, "to", None)) else t for t in (x, mask))
    # Left to guess the mask, generate() hides every prompt token that equals the
    # pad id when that isn't also the EOS, and a chat prompt may hold real ones.
    masked = {} if mask is None else {"attention_mask": mask}
    pad_id = _pad_token_id(tok)
    with torch.no_grad():
        out = model.generate(x, do_sample=True, temperature=0.8, top_p=0.9, repetition_penalty=1.1, no_repeat_ngram_size=4,
                             max_new_tokens=max_new_tokens, num_return_sequences=n, pad_token_id=pad_id, **masked)
    shape = getattr(x, "shape", ())
    prompt_len = shape[1] if len(shape) >= 2 else (shape[0] if len(shape) == 1 else len(x))
    results: list[str] = []
    for o in out:
        decoded = tok.decode(o[prompt_len:], skip_special_tokens=True)
        results.append(" / ".join(_split_lines(decoded)))
    return results


def unique(lines: list[str]) -> list[str]:
    seen, out = set(), []
    for line in lines:
        if not isinstance(line, str):
            continue
        cleaned = setup(line.strip(_INVISIBLE_EDGE)).strip(_INVISIBLE_EDGE)
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out


def load():
    import torch  # noqa: PLC0415
    from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: PLC0415

    raw_threads = os.environ.get("THREADS", "16")
    stripped_threads = raw_threads.strip()
    if not stripped_threads or not stripped_threads.isascii() or not stripped_threads.isdigit():
        raise ValueError(f"THREADS must be a positive integer, got {raw_threads!r}")
    threads = int(stripped_threads)
    if threads < 1 or threads > _MAX_THREADS:
        raise ValueError(f"THREADS must be between 1 and {_MAX_THREADS}, got {raw_threads!r}")
    torch.set_num_threads(threads)
    raw_name = os.environ.get("MODEL", "teenydroid/embryo")
    if any(ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F for ch in raw_name):
        raise ValueError("MODEL must be a non-blank printable identifier")
    name = raw_name.strip()
    if not name:
        raise ValueError("MODEL must be a non-blank printable identifier")
    tok = AutoTokenizer.from_pretrained(name)
    if isinstance(getattr(tok, "chat_template", None), str):
        tok.chat_template = with_system(tok.chat_template)
    return AutoModelForCausalLM.from_pretrained(name).eval(), tok


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=sorted(ASKS))
    ap.add_argument("text", nargs="*")
    ap.add_argument("-n", type=_positive_int, default=8)
    args = ap.parse_args(argv)
    # Asked to rewrite nothing, the model still answers, with something it made up.
    if "{}" in ASKS[args.mode] and not args.text:
        ap.error(f"{args.mode} needs a text that is not blank")
    if "{}" not in ASKS[args.mode] and args.text:
        ap.error(f"{args.mode} takes no text, and would drop yours: try theory or ask")
    prompts: list[str] = []
    for text in args.text or [""]:
        try:
            prompts.append(ask(args.mode, text))
        except ValueError as exc:
            ap.error(str(exc))
    model, tok = load()
    for user in prompts:
        print(f"=== {user}")
        for line in unique(candidates(model, tok, user, args.n)):
            print(f"  - {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
