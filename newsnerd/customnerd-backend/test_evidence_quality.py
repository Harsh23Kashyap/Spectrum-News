import unittest
from datetime import datetime, timezone
import evidence_quality as eq

NOW = datetime(2026, 10, 7, tzinfo=timezone.utc)
Q = "Faroe Islands fishing quota dispute"


def art(title, url="http://news.example/a", pub="Mon, 05 Oct 2026 10:00:00 GMT", summary=""):
    return dict(title=title, url=url, published=pub, summary=summary, source="S")


class T(unittest.TestCase):
    def test_keeps_relevant_fresh(self):
        k, r = eq.assess([art("Faroe Islands fishing quota dispute ends")], Q, now=NOW)
        self.assertEqual((len(k), len(r)), (1, 0))

    def test_rejects_passing_mention(self):
        k, r = eq.assess([art("Stocks fall as banks slide", summary="mention of Faroe once")], Q, now=NOW)
        self.assertEqual(len(k), 0); self.assertIn("weakly", r[0]["reason"])

    def test_rejects_stale(self):
        k, r = eq.assess([art("Faroe Islands fishing quota dispute", pub="Thu, 06 Mar 2014 10:00:00 GMT")], Q, now=NOW)
        self.assertIn("stale", r[0]["reason"])

    def test_rejects_low_quality_domain(self):
        k, r = eq.assess([art("Faroe Islands fishing quota dispute", url="https://x.blogspot.com/p")], Q, now=NOW)
        self.assertIn("low-quality", r[0]["reason"])

    def test_dedups_wire_copies(self):
        a = art("Faroe Islands fishing quota dispute ends - Reuters", url="http://a/1")
        b = art("Faroe Islands fishing quota dispute ends - Evening Standard", url="http://b/2")
        k, r = eq.assess([a, b], Q, now=NOW)
        self.assertEqual(len(k), 1); self.assertIn("duplicate", r[0]["reason"])

    def test_requires_named_subject(self):
        k, r = eq.assess([art("Greek prime minister vows to act")], "Prime minister of Atlantis resigns", now=NOW)
        self.assertEqual(len(k), 0); self.assertIn("named subject", r[0]["reason"])
        k, r = eq.assess([art("Atlantis prime minister resigns")], "Prime minister of Atlantis resigns", now=NOW)
        self.assertEqual(len(k), 1)

    def test_no_entity_no_check(self):
        self.assertTrue(eq.mentions_entity(art("anything"), "what happened last night"))

    def test_never_raises(self):
        k, r = eq.assess([None], Q, now=NOW)
        self.assertEqual(len(k), 1)


if __name__ == "__main__":
    unittest.main()
