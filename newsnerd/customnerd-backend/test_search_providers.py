import unittest
import search_providers as sp


class E(Exception):
    def __init__(self, code=None): self.code = code


class T(unittest.TestCase):
    def test_cache(self):
        n = [0]
        def fn(q, days=14): n[0] += 1; return [dict(title="x")]
        p = sp.Provider("a", fn, min_interval=0)
        self.assertEqual(p.call("q")[1], "ok"); self.assertEqual(p.call("q")[1], "cached"); self.assertEqual(n[0], 1)

    def test_breaker_opens_on_429_and_closes(self):
        def fn(q, days=14): raise E(429)
        p = sp.Provider("a", fn, min_interval=0, cooldown=100)
        self.assertTrue(p.call("q")[1].startswith("error"))
        self.assertEqual(p.call("q2")[1], "skipped")
        self.assertTrue(p.available(now=p.open_until + 1))

    def test_breaker_opens_after_repeated_failures(self):
        def fn(q, days=14): raise RuntimeError()
        p = sp.Provider("a", fn, min_interval=0, fail_limit=2)
        p.call("a"); p.call("b")
        self.assertEqual(p.call("c")[1], "skipped")

    def test_key_required(self):
        import os; os.environ.pop("ZZ_KEY", None)
        p = sp.Provider("a", lambda q, days=14: [1], needs_key="ZZ_KEY")
        self.assertEqual(p.call("q")[1], "skipped")

    def test_search_all_survives_a_failing_provider(self):
        class X: pass
        sp._PROVIDERS = [sp.Provider("ok", lambda q, days=14: [dict(title="t")], min_interval=0),
                         sp.Provider("bad", lambda q, days=14: 1 / 0, min_interval=0)]
        try:
            items, st = sp.search_all(X, "q")
            self.assertEqual(len(items), 1); self.assertEqual(st["ok"], "ok"); self.assertTrue(st["bad"].startswith("error"))
        finally:
            sp._PROVIDERS = None


if __name__ == "__main__":
    unittest.main()
