"""make_release.py reads a run's records before it clears the last good bundle, and draws a one-point series."""
from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
import zlib
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "brain" / "skills" / "own-model" / "embryo" / "make_release.py"
EVALS = {"base_books": 2.9, "final_books": 2.7, "base_chat": {"voice": 4.5}, "final_chat": {"voice": 4.0}}
BLUE, ORANGE = bytes((37, 99, 235)), bytes((234, 88, 12))


def load_release():
    spec = importlib.util.spec_from_file_location("embryo_make_release_read_first", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_run(run: Path) -> None:
    (run / "release").mkdir(parents=True)
    (run / "release" / "model.safetensors").write_bytes(b"new weights")
    (run / "loss.csv").write_text("stage,step,train_loss,eval_loss\nbase,0,,2.9\nchat,50,4.2,4.0\n", encoding="utf-8")
    (run / "gen.json").write_text(json.dumps({"gm": {"embryo": ["a"], "base": ["b"]}}), encoding="utf-8")
    (run / "evals.json").write_text(json.dumps(EVALS), encoding="utf-8")
    (run / "run.json").write_text(json.dumps({"fingerprint": "new"}), encoding="utf-8")


def write_bundle(bundle: Path) -> dict[str, bytes]:
    bundle.mkdir()
    old = {"model.safetensors": b"last good weights", "config.json": b"{}", "samples.txt": b"old samples",
           "loss.csv": b"old loss", "README.md": b"# card"}
    for name, data in old.items():
        (bundle / name).write_bytes(data)
    return old


def pixels(png: bytes) -> bytes:
    at = png.index(b"IDAT")
    size = int.from_bytes(png[at - 4:at], "big")
    return zlib.decompress(png[at + 4:at + 4 + size])


class ReadBeforeClearTest(unittest.TestCase):
    def setUp(self) -> None:
        self.release = load_release()

    def test_a_damaged_run_is_refused_with_the_last_bundle_untouched(self) -> None:
        damaged = {
            "a run.json cut off by the timeout": ("run.json", ""),
            "half a gen.json": ("gen.json", '{"gm": {"embryo": ["a"'),
            "no answers from the base": ("gen.json", json.dumps({"gm": {"embryo": ["a"]}})),
            "a gen.json that is a list": ("gen.json", "[]"),
            "no final loss": ("evals.json", json.dumps({k: v for k, v in EVALS.items() if k != "final_books"})),
            "a loss that is null": ("evals.json", json.dumps({**EVALS, "final_chat": {"voice": None}})),
        }
        for what, (name, text) in damaged.items():
            with self.subTest(what), tempfile.TemporaryDirectory() as tmp:
                run, bundle = Path(tmp) / "run", Path(tmp) / "bundle"
                write_run(run)
                old = write_bundle(bundle)
                (run / name).write_text(text, encoding="utf-8")
                stop: BaseException | None = None
                try:
                    with redirect_stdout(io.StringIO()):
                        self.release.main(str(run), str(bundle))
                except (Exception, SystemExit) as exc:  # noqa: BLE001 - which one it is, is asserted below
                    stop = exc
                self.assertEqual({p.name: p.read_bytes() for p in bundle.iterdir()}, old)
                self.assertIsInstance(stop, SystemExit)
                self.assertIn(name, str(stop))

    def test_a_sound_run_still_replaces_the_old_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run, bundle = Path(tmp) / "run", Path(tmp) / "bundle"
            write_run(run)
            write_bundle(bundle)
            out = io.StringIO()
            with redirect_stdout(out):
                self.release.main(str(run), str(bundle))
            self.assertEqual((bundle / "model.safetensors").read_bytes(), b"new weights")
            self.assertFalse((bundle / "config.json").exists())
            self.assertEqual((bundle / "README.md").read_bytes(), b"# card")
            self.assertEqual((bundle / "loss.csv").read_bytes(), (run / "loss.csv").read_bytes())
            samples = (bundle / "samples.txt").read_text(encoding="utf-8")
            self.assertIn("my voice 4.500 -> 4.000.\n\n=== gm\n--- embryo\n 1. a\n--- base\n 1. b\n\n", samples)
            self.assertEqual(json.loads(out.getvalue())["trained_on"], {"fingerprint": "new"})

    def test_a_series_of_one_point_shows_on_the_chart(self) -> None:
        books = [(0.0, 3.0), (50.0, 2.8)]
        drawn = pixels(self.release.png({"books": books, "voice": [(60.0, 2.9)]}))
        self.assertIn(BLUE, drawn)
        self.assertIn(ORANGE, drawn)
        self.assertNotIn(ORANGE, pixels(self.release.png({"books": books, "voice": []})))


if __name__ == "__main__":
    unittest.main()
