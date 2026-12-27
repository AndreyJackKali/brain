"""The verbs of hands/dripsplan.

  R  validate <config>   read a YAML or JSON config, print ok with counts
                         or one error line per problem, exit 1 on any
  R  emit <config>       the ordered call plan as byte-deterministic JSON
                         with a human echo, dry run only, nothing signed

This hand holds no key, opens no socket and signs nothing, ever.
"""
from __future__ import annotations

import sys

from teeny_hands.dripsplan import config


_HELP_FLAGS = ("-h", "--help")
_VERBS = ("validate", "emit")
_USAGE = "usage: dripsplan validate <config.yaml|json> | dripsplan emit <config.yaml|json>"


def _has_bad_path_char(path: str) -> bool:
    return any(
        ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F or 0xD800 <= ord(ch) <= 0xDFFF
        for ch in path
    )


def main(argv):
    """`dripsplan validate <config>` or `dripsplan emit <config>`."""
    if argv is None or isinstance(argv, (str, bytes)):
        print(_USAGE, file=sys.stderr)
        return 2
    try:
        args = list(argv)
    except TypeError:
        print(_USAGE, file=sys.stderr)
        return 2
    if not all(isinstance(arg, str) for arg in args):
        print(_USAGE, file=sys.stderr)
        return 2
    if not args:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    if (
        (len(args) == 1 and args[0] in _HELP_FLAGS)
        or (len(args) == 2 and args[0] in _VERBS and args[1] in _HELP_FLAGS)
    ):
        print(__doc__.strip())
        return 0
    if len(args) == 3 and args[0] in _VERBS and args[1] == "--":
        args = [args[0], args[2]]
    elif len(args) != 2 or args[0] not in _VERBS or args[1] == "--":
        print(_USAGE, file=sys.stderr)
        return 2
    if not args[1] or _has_bad_path_char(args[1]):
        print("error: invalid config path", file=sys.stderr)
        return 1
    return config.main(args)


def run():
    """Entry point for `python -m teeny_hands.dripsplan.cli`."""
    sys.exit(main(sys.argv[1:]))


if __name__ == "__main__":
    run()
