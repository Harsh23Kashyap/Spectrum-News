import os, unittest
import agentic_engine as ae, extra_sources as es, reference_sources as rs

class T(unittest.TestCase):
    def tearDown(self): os.environ.pop("NEWSNERD_AGENTIC", None)

    def test_off_by_default_returns_input(self):
        arts = [dict(title="a", url="u")]
        out, rep = ae.augment("senate vote", arts)
        self.assertIs(out, arts); self.assertFalse(rep["used"])

    def test_merge_dedupe_and_cap(self):
        os.environ["NEWSNERD_AGENTIC"] = "1"
        old = es.fetch_all
        extra = [dict(title="Senate vote fails today", url="https://x/1", source="BBC", summary="senate vote"),
                 dict(title="Senate vote fails again", url="https://x/2", source="BBC", summary="senate vote"),
                 dict(title="Existing", url="https://x/0", source="BBC", summary="senate vote")]
        es.fetch_all = lambda *a, **k: (extra, {})
        try:
            have = [dict(title="Existing", url="https://x/0", source="CNN")]
            out, rep = ae.augment("senate vote fails", have)
        finally:
            es.fetch_all = old
        urls = [a["url"] for a in out]
        self.assertEqual(urls.count("https://x/0"), 1)
        self.assertEqual(rep["added"], 2); self.assertTrue(rep["used"])

    def test_failure_returns_input(self):
        os.environ["NEWSNERD_AGENTIC"] = "1"
        old = es.fetch_all
        def boom(*a, **k): raise RuntimeError("x")
        es.fetch_all = boom
        arts = [dict(title="a", url="u")]
        try:
            out, rep = ae.augment("senate vote", arts)
        finally:
            es.fetch_all = old
        self.assertIs(out, arts); self.assertEqual(rep["error"], "RuntimeError")

    def test_outlet_cap(self):
        items = [dict(source="A", url=str(i)) for i in range(5)] + [dict(source="B", url="b")]
        self.assertEqual(len(ae.outlet_cap(items, 2)), 3)

    def test_reference_window_contained(self):
        os.environ["NEWSNERD_AGENTIC"] = "1"
        old = rs.fetch_reference
        def boom(q): raise OSError()
        rs.fetch_reference = boom
        try: self.assertEqual(ae.reference_window("q"), [])
        finally: rs.fetch_reference = old

    def test_finalize_off_returns_input(self):
        self.assertEqual(ae.finalize("x [9]", [dict(title="a")], "q"), ("x [9]", dict(used=False)))

    def test_finalize_drops_dangling_citation(self):
        os.environ["NEWSNERD_AGENTIC"] = "1"
        ans = "The vote failed [1] and [7]. " + "word " * 70
        out, rep = ae.finalize(ans, [dict(title="a", source="BBC"), dict(title="b", source="CNN")], "senate vote")
        self.assertNotIn("[7]", out); self.assertIn("[1]", out); self.assertTrue(rep["used"])

    def test_focused_filter_drops_generic_words(self):
        items = [dict(title="Man arrested over fire %d" % i, summary="") for i in range(40)] + [dict(title="Marine arrested in Okinawa", summary="")]
        out = es.focused_filter(items, "Marine arrested in Okinawa over death of woman")
        self.assertEqual([a["title"] for a in out], ["Marine arrested in Okinawa"])

    def test_wikipedia_not_in_window_one(self):
        os.environ["NEWSNERD_AGENTIC"] = "1"
        old = es.fetch_all
        es.fetch_all = lambda *a, **k: ([dict(title="Senate vote fails", url="w", source="Wikipedia", summary="senate vote")], {})
        try: out, rep = ae.augment("senate vote fails", [])
        finally: es.fetch_all = old
        self.assertEqual(rep["added"], 0)

    def test_reference_block(self):
        os.environ["NEWSNERD_AGENTIC"] = "1"
        old = rs.fetch_reference
        rs.fetch_reference = lambda q: ([dict(title="Okinawa", url="https://w/o", source="Wikipedia", text="Island")], {})
        try: b = ae.reference_block("q")
        finally: rs.fetch_reference = old
        self.assertIn("Background reading", b); self.assertIn("https://w/o", b)

    def test_reference_block_failure_is_empty(self):
        os.environ["NEWSNERD_AGENTIC"] = "1"
        old = rs.fetch_reference
        def boom(q): raise OSError()
        rs.fetch_reference = boom
        try: self.assertEqual(ae.reference_block("q"), "")
        finally: rs.fetch_reference = old

    def test_reference_query_and_filter(self):
        self.assertEqual(ae.reference_query("Okinawa US military bases history and the latest arrest"), "US Okinawa military")
        os.environ["NEWSNERD_AGENTIC"] = "1"
        old = rs.fetch_reference
        rs.fetch_reference = lambda q: ([dict(title="Gun", url="a", source="Internet Archive", text=""), dict(title="Okinawa", url="w", source="Wikipedia", text="")], {})
        try: b = ae.reference_block("Okinawa")
        finally: rs.fetch_reference = old
        self.assertIn("Okinawa", b); self.assertNotIn("Gun", b)

if __name__ == "__main__": unittest.main()
