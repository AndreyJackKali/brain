"""The verbs of hands/dripsplan.

  R  validate <config>   read a YAML or JSON config, print ok with counts
                         or one error line per problem, exit 1 on any
  R  emit <config>       the ordered call plan as byte-deterministic JSON
                         with a human echo, dry run only, nothing signed

This hand holds no key, opens no socket and signs nothing, ever.
"""
from __future__ import annotations

import itertools
import os
import select
import sys
import unicodedata

from teeny_hands.dripsplan import config


_HELP_FLAGS = ("-h", "--help")
_VERBS = ("validate", "emit")
_USAGE = "usage: dripsplan validate <config.yaml|json> | dripsplan emit <config.yaml|json>"
_MAX_PATH_LEN = 4096
_INVISIBLE_FILLERS = frozenset(
    {"\u115f", "\u1160", "\u17b4", "\u17b5", "\u180e", "\u2800", "\u3164", "\uffa0"}
)


def _is_variation_selector(code: int) -> bool:
    return 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF


def _has_bad_path_char(path: str) -> bool:
    if len(path) > _MAX_PATH_LEN or not path.strip() or not path.isprintable():
        return True
    has_visible_base = False
    for ch in path:
        code = ord(ch)
        cat = unicodedata.category(ch)
        if (
            code < 0x20
            or 0x7F <= code <= 0x9F
            or 0xD800 <= code <= 0xDFFF
            or ch in _INVISIBLE_FILLERS
            or _is_variation_selector(code)
            or cat in ("Cf", "Cc", "Cs", "Zl", "Zp")
        ):
            return True
        if not ch.isspace() and cat not in ("Mn", "Mc", "Me"):
            has_visible_base = True
    return not has_visible_base


def _stdout_fd_broken(stream) -> bool:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return False
    if not isinstance(fd, int) or fd < 0:
        return True
    try:
        os.fstat(fd)
    except OSError:
        return True
    if hasattr(select, "poll"):
        poller = select.poll()
        poller.register(fd, select.POLLOUT)
        for _, event in poller.poll(0):
            if event & (select.POLLERR | select.POLLNVAL):
                return True
    return False


def _silence_broken_stdout(stream) -> None:
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return
    if not isinstance(fd, int) or fd < 0 or not _stdout_fd_broken(stream):
        return
    devnull = -1
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, fd)
    except OSError:
        pass
    finally:
        if devnull >= 0 and devnull != fd:
            try:
                os.close(devnull)
            except OSError:
                pass


def _print_stderr(message: str) -> None:
    err = sys.stderr
    if err is None or getattr(err, "closed", False):
        return
    try:
        print(message, file=err)
        err.flush()
    except (AttributeError, OSError, UnicodeEncodeError, ValueError):
        pass


def _print_stdout(message: str) -> bool:
    out = sys.stdout
    if out is None or getattr(out, "closed", False):
        return False
    if _stdout_fd_broken(out):
        _silence_broken_stdout(out)
        return False
    try:
        print(message, file=out)
        out.flush()
    except BrokenPipeError:
        _silence_broken_stdout(out)
        return False
    except (AttributeError, OSError, UnicodeEncodeError, ValueError):
        if _stdout_fd_broken(out):
            _silence_broken_stdout(out)
        return False
    return True


def main(argv):
    """`dripsplan validate <config>` or `dripsplan emit <config>`."""
    if argv is None or isinstance(argv, (str, bytes)):
        _print_stderr(_USAGE)
        return 2
    try:
        args = list(itertools.islice(iter(argv), 4))
    except TypeError:
        _print_stderr(_USAGE)
        return 2
    if len(args) > 3 or not all(isinstance(arg, str) for arg in args):
        _print_stderr(_USAGE)
        return 2
    if not args:
        _print_stderr(__doc__.strip())
        return 2
    if (
        (len(args) == 1 and args[0] in _HELP_FLAGS)
        or (len(args) == 2 and args[0] in _VERBS and args[1] in _HELP_FLAGS)
    ):
        return 0 if _print_stdout(__doc__.strip()) else 1
    escaped_path = False
    if len(args) == 3 and args[0] in _VERBS and args[1] == "--":
        args = [args[0], args[2]]
        escaped_path = True
    elif len(args) != 2 or args[0] not in _VERBS or args[1] == "--":
        _print_stderr(_USAGE)
        return 2
    if not escaped_path and args[1].startswith("-"):
        _print_stderr(_USAGE)
        return 2
    if not args[1] or _has_bad_path_char(args[1]):
        _print_stderr("error: invalid config path")
        return 1
    out = sys.stdout
    if out is None or getattr(out, "closed", False):
        return 1
    if _stdout_fd_broken(out):
        _silence_broken_stdout(out)
        return 1
    try:
        code = int(config.main(args))
        if not getattr(out, "closed", False):
            out.flush()
            if _stdout_fd_broken(out):
                _silence_broken_stdout(out)
                return 1
        return code
    except KeyboardInterrupt:
        return 130
    except SystemExit as exc:
        return 0 if exc.code is None else (exc.code if isinstance(exc.code, int) else 1)
    except BrokenPipeError:
        _silence_broken_stdout(out)
        return 1
    except (AttributeError, OSError, UnicodeEncodeError, ValueError):
        if _stdout_fd_broken(out):
            _silence_broken_stdout(out)
        return 1


def run():
    """Entry point for `python -m teeny_hands.dripsplan.cli`."""
    sys.exit(main(sys.argv[1:]))


if __name__ == "__main__":
    run()
