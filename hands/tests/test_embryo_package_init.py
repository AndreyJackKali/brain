"""Regression tests for brain/skills/own-model/embryo package facade and isolated submodule loader."""
from __future__ import annotations

import importlib
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
OWN_MODEL_DIR = REPO / "brain" / "skills" / "own-model"
EMBRYO_DIR = OWN_MODEL_DIR / "embryo"


class EmbryoPackageInitTest(unittest.TestCase):
    def _import_embryo(self):
        saved_path = list(sys.path)
        for key in [k for k in sys.modules if k == "embryo" or k.startswith("embryo.")]:
            sys.modules.pop(key, None)
        sys.path.insert(0, str(OWN_MODEL_DIR))
        try:
            return importlib.import_module("embryo")
        finally:
            sys.path[:] = saved_path

    def test_package_exposes_pure_clean_helpers_without_torch(self) -> None:
        embryo = self._import_embryo()
        self.assertIsNotNone(getattr(embryo, "__file__", None))
        self.assertEqual(embryo.setup("gm. \n"), "gm.")
        self.assertEqual(embryo.keep("hello @friend"), "handle")
        self.assertIsNone(embryo.keep("the cables are humming tonight"))
        self.assertIn(embryo.SYSTEM, embryo.with_system(embryo.SMOL_SYSTEM) or "")

    def test_load_submodule_validates_names_and_does_not_leak_sys_path(self) -> None:
        embryo = self._import_embryo()
        before_path = [p for p in sys.path if p != str(EMBRYO_DIR)]
        saved_path = list(sys.path)
        sys.path[:] = list(before_path)
        try:
            sample = embryo.load_submodule("sample")
            self.assertEqual(sample.ask("doom", ""), "post something doomer")
            self.assertNotIn(str(EMBRYO_DIR), sys.path)

            for bad in ("", "../clean", "clean.py", " sample ", "unknown", None, 42):
                with self.assertRaises(ValueError):
                    embryo.load_submodule(bad)  # type: ignore[arg-type]
        finally:
            sys.path[:] = saved_path


if __name__ == "__main__":
    unittest.main()
