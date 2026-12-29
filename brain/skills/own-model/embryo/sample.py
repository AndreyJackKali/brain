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
from collections.abc import Sequence
import itertools
import os
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from clean import setup, with_system  # noqa: E402

ASKS = {
    "rewrite": "rewrite this in your voice: {}",
    "summarize": "summarize this in your voice: {}",
    "theory": "post a conspiracy theory about: {}",
    "doom": "post something doomer",
    "ask": "{}",
}

_INVISIBLE_FILLERS = "\u115f\u1160\u17b4\u17b5\u180e\u2800\u3164\uffa0"
_INVISIBLE_EDGE = " \t\r\n\v\f\u00a0\u00ad\x85\ufeff\u200b\u200c\u200d\u200e\u200f\u2028\u2029\u2060" + _INVISIBLE_FILLERS
_LINE_BREAKS = ("\r\n", "\r", "\u2028", "\u2029", "\x85")
_MAX_THREADS = 1024
_MAX_ARGV = 128
_MAX_CANDIDATES = 128


def _is_variation_selector(code: int) -> bool:
    return 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF


def _strip_edge_invisibles(text: str) -> str:
    start = 0
    end = len(text)
    while start < end:
        ch = text[start]
        code = ord(ch)
        if ch in _INVISIBLE_EDGE or _is_variation_selector(code) or unicodedata.category(ch) == "Cf":
            start += 1
        else:
            break
    while end > start:
        ch = text[end - 1]
        code = ord(ch)
        if ch in _INVISIBLE_EDGE or _is_variation_selector(code) or unicodedata.category(ch) == "Cf":
            end -= 1
        else:
            break
    return text[start:end]


def _has_control_or_surrogate(text: str) -> bool:
    for ch in text:
        code = ord(ch)
        if code < 0x20 or 0x7F <= code <= 0x9F or 0xD800 <= code <= 0xDFFF:
            return True
    return False


def _has_visible_content(text: str) -> bool:
    for ch in text:
        code = ord(ch)
        cat = unicodedata.category(ch)
        if (
            ch.isspace()
            or ch in _INVISIBLE_EDGE
            or _is_variation_selector(code)
            or cat in ("Cf", "Cc", "Cs", "Zl", "Zp", "Mn", "Mc", "Me")
        ):
            continue
        return True
    return False


def _clean_prompt_text(text: str) -> str:
    cleaned = _strip_edge_invisibles(setup(_strip_edge_invisibles(text)))
    if not cleaned or _has_control_or_surrogate(cleaned) or not _has_visible_content(cleaned):
        return ""
    return cleaned


def _fd_is_closed(stream) -> bool:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return False
    if not isinstance(fd, int) or fd < 0:
        return False
    try:
        os.fstat(fd)
    except OSError:
        return True
    return False


def _silence_broken_stdout(stream) -> None:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return
    if not isinstance(fd, int) or fd < 0:
        return
    devnull = -1
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        if devnull != fd:
            os.dup2(devnull, fd)
    except OSError:
        pass
    finally:
        if devnull >= 0 and devnull != fd:
            try:
                os.close(devnull)
            except OSError:
                pass


def _write_line_safe(stream, text: str) -> None:
    encoding = getattr(stream, "encoding", None)
    line = text + "\n"
    if isinstance(encoding, str) and encoding:
        try:
            line.encode(encoding, errors="strict")
        except LookupError:
            pass
        except UnicodeEncodeError:
            line = line.encode(encoding, errors="backslashreplace").decode(encoding)
    stream.write(line)


def _split_lines(text: str) -> list[str]:
    normalized = text
    for sep in _LINE_BREAKS:
        normalized = normalized.replace(sep, "\n")
    out: list[str] = []
    for raw_line in normalized.split("\n"):
        trimmed = _strip_edge_invisibles(raw_line)
        if trimmed and _has_visible_content(trimmed):
            out.append(trimmed)
    return out


def _positive_int(value: str) -> int:
    if not isinstance(value, str) or not value or len(value) > 9 or not value.isascii() or not value.isdigit():
        raise argparse.ArgumentTypeError("-n must be a positive ASCII integer")
    number = int(value)
    if number < 1 or number > _MAX_CANDIDATES:
        raise argparse.ArgumentTypeError(f"-n must be between 1 and {_MAX_CANDIDATES}")
    return number


def ask(mode: str, text: str) -> str:
    template = ASKS.get(mode)
    if template is None:
        raise ValueError(f"unknown mode {mode!r}")
    if not isinstance(text, str):
        raise ValueError(f"{mode} text must be a string")
    if "{}" not in template:
        return template
    normalized = text
    for sep in _LINE_BREAKS:
        normalized = normalized.replace(sep, " ")
    cleaned = _clean_prompt_text(normalized)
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


def _prompt_token_length(x) -> int:
    shape = getattr(x, "shape", None)
    if isinstance(shape, (tuple, list)) and len(shape) >= 2:
        return int(shape[1])
    if isinstance(shape, (tuple, list)) and len(shape) == 1:
        return int(shape[0])
    if isinstance(x, Sequence) and not isinstance(x, (str, bytes, bytearray)):
        if len(x) > 0 and isinstance(x[0], Sequence) and not isinstance(x[0], (str, bytes, bytearray)):
            return len(x[0])
        return len(x)
    return len(x)


def candidates(model, tok, user: str, n: int, max_new_tokens: int = 90) -> list[str]:
    if not isinstance(user, str):
        raise ValueError("user prompt must not be blank")
    normalized_user = user
    for sep in _LINE_BREAKS:
        normalized_user = normalized_user.replace(sep, " ")
    clean_user = _clean_prompt_text(normalized_user)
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
    prompt_len = _prompt_token_length(x)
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
        cleaned = _clean_prompt_text(line)
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out


def _is_bad_model_char(ch: str) -> bool:
    code = ord(ch)
    cat = unicodedata.category(ch)
    return (
        code < 0x20
        or 0x7F <= code <= 0x9F
        or 0xD800 <= code <= 0xDFFF
        or ch in _INVISIBLE_FILLERS
        or _is_variation_selector(code)
        or cat in ("Cf", "Cc", "Cs", "Zl", "Zp")
    )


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
    if any(_is_bad_model_char(ch) for ch in raw_name):
        raise ValueError("MODEL must be a non-blank printable identifier")
    name = raw_name.strip()
    if not name or name.startswith("-") or not _has_visible_content(name):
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
    if argv is None or isinstance(argv, (str, bytes, bytearray, memoryview, range)) or not isinstance(argv, Sequence):
        ap.error("argv must be a sequence of strings")
    bounded = list(itertools.islice(iter(argv), _MAX_ARGV + 1))
    if len(bounded) > _MAX_ARGV or not all(isinstance(item, str) for item in bounded):
        ap.error("argv must be a bounded sequence of strings")
    args = ap.parse_args(bounded)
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
    out = sys.stdout
    if out is None or getattr(out, "closed", False):
        return 1
    if _fd_is_closed(out):
        _silence_broken_stdout(out)
        return 1
    try:
        model, tok = load()
        rendered_groups = [(user, unique(candidates(model, tok, user, args.n))) for user in prompts]
    except KeyboardInterrupt:
        return 130
    try:
        for user, lines in rendered_groups:
            _write_line_safe(out, f"=== {user}")
            for line in lines:
                _write_line_safe(out, f"  - {line}")
        out.flush()
    except KeyboardInterrupt:
        return 130
    except (BrokenPipeError, OSError):
        _silence_broken_stdout(out)
        return 1
    except ValueError:
        if _fd_is_closed(out):
            _silence_broken_stdout(out)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
