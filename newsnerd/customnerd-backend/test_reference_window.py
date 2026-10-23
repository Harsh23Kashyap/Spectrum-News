import os, unittest
os.environ["NEWSNERD_AGENTIC"] = "1"
import agentic_engine as ae


class ReferenceAnswerTest(unittest.TestCase):
    def setUp(self): self._rw = ae.reference_window
    def tearDown(self): ae.reference_window = self._rw

    def test_answer_uses_docs_and_drops_bad_citations(self):
        ae.reference_window = lambda q: [dict(title="T", source="Wikipedia", url="u", text="Some history.")]
        r = ae.reference_answer("q", lambda s, u: "It happened [1] and [7].")
        self.assertTrue(r["used"]); self.assertEqual(r["answer"], "It happened [1] and.")
        self.assertEqual(len(r["sources"]), 1)

    def test_no_docs_is_honest(self):
        ae.reference_window = lambda q: []
        self.assertIn("No reference documents", ae.reference_answer("q", lambda s, u: "x")["answer"])

    def test_llm_failure_never_raises(self):
        ae.reference_window = lambda q: [dict(title="T", source="W", url="u", text="t")]
        def boom(s, u): raise RuntimeError("x")
        r = ae.reference_answer("q", boom)
        self.assertEqual(len(r["sources"]), 1); self.assertTrue(r["answer"])

    def test_off_without_flag(self):
        os.environ["NEWSNERD_AGENTIC"] = "0"
        try: self.assertEqual(ae.reference_answer("q", None)["answer"], "Reference window is off.")
        finally: os.environ["NEWSNERD_AGENTIC"] = "1"


if __name__ == "__main__":
    unittest.main()
