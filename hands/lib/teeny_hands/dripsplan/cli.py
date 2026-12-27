"""The verbs of hands/dripsplan.

  R  validate <config>   read a YAML or JSON config, print ok with counts
                         or one error line per problem, exit 1 on any
  R  emit <config>       the ordered call plan as byte-deterministic JSON
                         with a human echo, dry run only, nothing signed

This hand holds no key, opens no socket and signs nothing, ever.
"""
from __future__ import annotations

import itertools
import sys

from teeny_hands.dripsplan import config


_HELP_FLAGS = ("-h", "--help")
_VERBS = ("validate", "emit")
_USAGE = "usage: dripsplan validate <config.yaml|json> | dripsplan emit <config.yaml|json>"


def _has_bad_path_char(path: str) -> bool:
    return not path.isprintable() or any(
        ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F or 0xD800 <= ord(ch) <= 0xDFFF
        for ch in path
    )


def _print_stderr(message: str) -> None:
    try:
        print(message, file=sys.stderr)
    except (OSError, UnicodeEncodeError):
        pass


def _print_stdout(message: str) -> bool:
    try:
        print(message)
        sys.stdout.flush()
    except (OSError, UnicodeEncodeError):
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
    try:
        code = config.main(args)
        sys.stdout.flush()
        return code
    except (OSError, UnicodeEncodeError):
        return 1


def run():
    """Entry point for `python -m teeny_hands.dripsplan.cli`."""
    sys.exit(main(sys.argv[1:]))


if __name__ == "__main__":
    run()
