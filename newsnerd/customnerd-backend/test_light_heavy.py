import os, unittest
os.environ["NEWSNERD_AGENTIC"] = "1"
import agentic_engine as ae, extra_sources as ex, news_intent


class LightHeavyTest(unittest.TestCase):
    def setUp(self): self._f, self._r = ex.fetch_all, news_intent.route
    def tearDown(self): ex.fetch_all, news_intent.route = self._f, self._r

    def _run(self, mode):
        seen = {}
        arts = [dict(title="t%d" % i, url="http://x/%d" % i, source="S") for i in range(5)]
        ex.fetch_all = lambda q, f, days=14, newsapi_key=None, heavy=True, **k: (seen.update(heavy=heavy) or [dict(title="Faroe fishing quota %s" % ["talks","court","vote","fleet","ban","deal","fines","boats"][i], url="http://n/%d" % i, source="N%d" % i, summary="Faroe fishing quota") for i in range(8)], {})
        news_intent.route = lambda q, llm=None: dict(category="general", mode=mode, profile=dict(feeds=["world"], days=14, diversity=5))
        out, rep = ae.augment("Faroe fishing quota", [])
        return seen["heavy"], rep["added"]

    def test_light_is_narrow(self):
        h, n = self._run("light"); self.assertFalse(h); self.assertLessEqual(n, 3)

    def test_heavy_is_wide(self):
        h, n = self._run("heavy"); self.assertTrue(h); self.assertGreater(n, 3)


if __name__ == "__main__":
    unittest.main()
