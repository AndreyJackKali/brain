"""Security and integrity tests for teeny_hands.keychain.store."""

from __future__ import annotations

import base64
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
LIB = HERE.parent.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from teeny_hands import hand  # noqa: E402
from teeny_hands.keychain import store  # noqa: E402

T0 = 1_789_369_200.0


class KeychainSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "secrets").mkdir()
        self.key = base64.b64encode(os.urandom(32)).decode()
        (self.root / "secrets" / "keychain.env").write_text(f"KEYCHAIN_KEY={self.key}\n", encoding="utf-8")
        self._env = dict(os.environ)
        os.environ["TEENY_ROOT"] = str(self.root)
        os.environ["TEENY_NOW"] = str(T0)
        hand._ENV_CACHE = None

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)
        hand._ENV_CACHE = None
        self.tmp.cleanup()

    def test_secret_for_rejects_malformed_and_spoofed_hosts(self) -> None:
        store.create("example.com", "teeny")
        word = store._open("example.com", "teeny")[1]  # noqa: SLF001
        self.assertEqual(store.secret_for("accounts.example.com."), word)
        for bad_host in (
            ".example.com",
            "https://evil.tld/.example.com",
            "user@foo.example.com",
            "evil..example.com",
            "example.com/login",
            "evil.com\n.example.com",
            "  ",
            "",
            None,
            123,
            True,
        ):
            with self.subTest(host=bad_host), self.assertRaises(hand.HandError):
                store.secret_for(bad_host)  # type: ignore[arg-type]

    def test_site_handle_and_site_of_reject_non_strings_and_malformed_values(self) -> None:
        for bad in (None, True, False, 123, ["example.com"], {"site": "example.com"}):
            with self.subTest(fn="site", value=bad), self.assertRaises(hand.HandError):
                store.site(bad)
            with self.subTest(fn="handle", value=bad), self.assertRaises(hand.HandError):
                store.handle(bad)
            with self.subTest(fn="site_of", value=bad), self.assertRaises(hand.HandError):
                store.site_of(bad)  # type: ignore[arg-type]

        for bad_host in ("", "   ", ".example.com", "a..example.com", "https://example.com", "example.com.."):
            with self.subTest(host=bad_host), self.assertRaises(hand.HandError):
                store.site_of(bad_host)

        self.assertEqual(store.site("www.com"), "www.com")
        self.assertEqual(store.site("www.example.com"), "example.com")
        self.assertEqual(store.site_of("accounts.example.co.uk."), "example.co.uk")
        self.assertEqual(store.site_of("sub.xn--e1afmkfd.xn--p1ai"), "xn--e1afmkfd.xn--p1ai")

    def test_open_preserves_stored_www_prefix_without_double_stripping(self) -> None:
        store.create("www.www.example.com", "teeny")
        word = store._open("www.example.com", "teeny")[1]  # noqa: SLF001
        self.assertEqual(store.secret_for("www.example.com"), word)
        self.assertEqual(store.secret_for("login.www.example.com"), word)

    def test_db_tightens_existing_permissions_and_rejects_symlink(self) -> None:
        db_path = self.root / "state" / "keychain.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        db_path.write_bytes(b"")
        os.chmod(db_path, 0o644)
        store.create("example.com", "teeny")
        self.assertEqual(db_path.stat().st_mode & 0o777, 0o600)

        other = self.root / "outside.db"
        other.write_bytes(b"")
        db_path.unlink()
        db_path.symlink_to(other)
        with self.assertRaises(hand.HandError):
            store.listing()

    def test_key_file_rejects_symlink_binary_and_empty_key(self) -> None:
        key_file = self.root / "secrets" / "keychain.env"
        other = self.root / "other.env"
        other.write_text(f"KEYCHAIN_KEY={self.key}\n", encoding="utf-8")
        key_file.unlink()
        key_file.symlink_to(other)
        with self.assertRaises(hand.HandError):
            store.create("example.com", "teeny")
        self.assertFalse(store.ready())

        key_file.unlink()
        key_file.write_bytes(b"\xff\xfe\xfd")
        with self.assertRaises(hand.HandError):
            store.create("example.com", "teeny")

        key_file.write_text("KEYCHAIN_KEY=\n", encoding="utf-8")
        with self.assertRaises(hand.HandError):
            store.create("example.com", "teeny")

    def test_open_rejects_corrupt_nonce_or_ciphertext_cleanly(self) -> None:
        store.create("example.com", "teeny")
        conn = sqlite3.connect(self.root / "state" / "keychain.db")
        conn.execute("UPDATE keychain SET nonce = ? WHERE site = 'example.com'", (b"short",))
        conn.commit()
        conn.close()
        with self.assertRaises(hand.HandError):
            store._open("example.com", "teeny")  # noqa: SLF001

        conn = sqlite3.connect(self.root / "state" / "keychain.db")
        conn.execute("UPDATE keychain SET nonce = ?, sealed = ? WHERE site = 'example.com'",
                     (os.urandom(12), b"tiny"))
        conn.commit()
        conn.close()
        with self.assertRaises(hand.HandError):
            store._open("example.com", "teeny")  # noqa: SLF001

    def test_create_rejects_non_finite_clock(self) -> None:
        with mock.patch.object(hand, "now", return_value=float("nan")):
            with self.assertRaises(hand.HandError):
                store.create("example.com", "teeny")
        with mock.patch.object(hand, "now", return_value=float("inf")):
            with self.assertRaises(hand.HandError):
                store.create("example.com", "teeny")

    def test_concurrent_create_and_account_for_serialize_under_lock(self) -> None:
        entered = threading.Event()
        release = threading.Event()
        orig_generate = store.generate
        gen_calls = 0

        def slow_generate() -> str:
            nonlocal gen_calls
            gen_calls += 1
            entered.set()
            release.wait(timeout=5)
            return orig_generate()

        results: list[object] = []
        errors: list[BaseException] = []

        def worker_create() -> None:
            try:
                results.append(store.create("example.com", "teeny"))
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        def worker_account_for() -> None:
            try:
                results.append(store.account_for("example.com", create_handle="teeny"))
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        with mock.patch.object(store, "generate", side_effect=slow_generate):
            t1 = threading.Thread(target=worker_create)
            t2 = threading.Thread(target=worker_account_for)
            t1.start()
            self.assertTrue(entered.wait(timeout=5))
            t2.start()
            release.set()
            t1.join(timeout=10)
            t2.join(timeout=10)
            self.assertFalse(t1.is_alive())
            self.assertFalse(t2.is_alive())

        self.assertEqual(errors, [])
        self.assertEqual(gen_calls, 1)
        created_flags = sorted(r["created"] for r in results if isinstance(r, dict))
        self.assertEqual(created_flags, [False, True])


if __name__ == "__main__":
    unittest.main()
