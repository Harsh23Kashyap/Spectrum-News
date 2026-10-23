import importlib
import sys
import unittest
from unittest import mock


def _import_main():
    """Import main, stubbing heavy third-party modules that are not installed."""
    for _ in range(60):
        try:
            return importlib.import_module("main")
        except ModuleNotFoundError as exc:
            full = exc.name or ""; name = full.split(".")[0]
            if not name or name in ("main",) or name + ".py" in __import__("os").listdir("."):
                raise
            sys.modules[name] = sys.modules.get(name) or mock.MagicMock(); sys.modules[full] = mock.MagicMock()
            for key in [k for k in sys.modules if k == "main"]:
                del sys.modules[key]
    raise ImportError("could not import main")


main = _import_main()


def art(title, desc=""):
    return {"title": title, "description": desc, "publishedAt": "2026-10-04"}


class EntityAnchorGate(unittest.TestCase):
    def test_nhl_houston_query_drops_unrelated_expand_stories(self):
        pool = [
            art("NHL Tonight: Capitals face Hurricanes"),
            art("NHL's Gary Bettman monitoring no-trade clauses"),
            art("Toronto hospital to greatly expand permanent housing program"),
            art("US looks to expand use of canoe-sized drones"),
            art("Democrats expand battleground for House"),
        ]
        out, stats = main._fast_prefilter_articles(
            pool, "Is the NHL planning to expand to Houston", {"short_or_ambiguous": False, "min_prefilter_score": 1})
        titles = [a["title"] for a in out]
        self.assertTrue(all("NHL" in t for t in titles), titles)
        self.assertEqual(len(out), 2)

    def test_both_entities_preferred(self):
        pool = [art("NHL owners discuss Houston franchise"), art("NHL scores"), art("Houston weather")]
        out, _ = main._fast_prefilter_articles(
            pool, "Is the NHL going to Houston", {"short_or_ambiguous": False, "min_prefilter_score": 1})
        self.assertEqual([a["title"] for a in out], ["NHL owners discuss Houston franchise"])

    def test_lowercase_query_unchanged(self):
        # Both match the query terms: since PRs #3/#4 the prefilter drops
        # zero-overlap headlines, so this isolates "no anchors, no anchor filtering".
        pool = [art("climate report"), art("new climate report released")]
        out, _ = main._fast_prefilter_articles(pool, "climate report", {"short_or_ambiguous": False, "min_prefilter_score": 1})
        self.assertEqual(len(out), 2)

    def test_mojibake_fixed(self):
        self.assertEqual(main.fix_mojibake("Hello\u00c2\u00a0\u00c2\u00a0ESPN"), "Hello ESPN")
        self.assertEqual(main.fix_mojibake("It\u00e2\u20ac\u2122s"), "It\u2019s")
        self.assertEqual(main.fix_mojibake("plain"), "plain")

    def test_output_titles_decoded(self):
        out, _ = main._fast_prefilter_articles(
            [art("NHL news\u00c2\u00a0\u00c2\u00a0ESPN")], "NHL Houston", {"short_or_ambiguous": False, "min_prefilter_score": 1})
        self.assertNotIn("\u00c2", out[0]["title"])


if __name__ == "__main__":
    unittest.main()
