"""Offline tests: every network call is replaced by fixture data."""
import json
import os
import sys
import unittest
from datetime import datetime, timezone

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "skills", "already-been-built", "scripts"))
import already_been_built as pa  # noqa: E402

FIX = os.path.join(HERE, "fixtures")
NOW = datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc)


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


def fake_get(url, accept="application/json", auth=False):
    if "api.github.com/search" in url:
        return fixture("github_search.json")
    if "hn.algolia.com" in url:
        return fixture("hn.json")
    if "registry.npmjs.org" in url:
        return fixture("npm.json")
    if "github.com/trending" in url:
        return fixture("trending.html")
    raise AssertionError("unexpected url " + url)


def failing_get(url, accept="application/json", auth=False):
    raise pa.FetchError("Could not reach %s" % url.split("/")[2])


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = pa.http_get

    def tearDown(self):
        pa.http_get = self._orig


class TrendingTest(Base):
    def test_parse(self):
        repos = pa.parse_trending(fixture("trending.html"))
        self.assertEqual(len(repos), 4)
        r = repos[0]
        self.assertEqual(r["repo"], "acme/token-diet")
        self.assertEqual(r["stars"], 12345)
        self.assertEqual(r["gained"], 2810)
        self.assertEqual(r["language"], "Python")
        self.assertIn("context", r["description"])
        self.assertEqual(repos[3]["language"], "")  # no language span

    def test_themes(self):
        th = dict(pa.themes(pa.parse_trending(fixture("trending.html"))))
        self.assertIn("claude code", th)
        self.assertNotIn("the", th)

    def test_render(self):
        out = pa.render_trending(pa.parse_trending(fixture("trending.html")), "weekly")
        self.assertIn("this week", out)
        self.assertIn("acme/token-diet", out)


class ScoreTest(unittest.TestCase):
    def test_supply_bounds(self):
        self.assertEqual(pa.score_supply(0, [], NOW)["score"], 0)
        huge = [{"stars": 200000, "created": NOW} for _ in range(10)]
        self.assertEqual(pa.score_supply(10 ** 6, huge, NOW)["score"], 100)

    def test_demand_bounds(self):
        self.assertEqual(pa.score_demand(0, 0, 0)["score"], 0)
        self.assertLessEqual(pa.score_demand(10 ** 7, 99, 99)["score"], 100)

    def test_verdict_matrix(self):
        self.assertEqual(pa.verdict(10, 60, 0)[0], "BUILD")
        self.assertEqual(pa.verdict(10, 5, 0)[0], "VALIDATE FIRST")
        self.assertEqual(pa.verdict(80, 60, 0)[0], "DIFFERENTIATE OR CONTRIBUTE")
        self.assertEqual(pa.verdict(80, 60, 5)[0], "RIDE THE WAVE, DIFFERENTLY")
        self.assertEqual(pa.verdict(80, 5, 0)[0], "SKIP OR USE EXISTING")

    def test_labels(self):
        self.assertEqual(pa.label_supply(0), "Blue ocean")
        self.assertEqual(pa.label_supply(99), "Red ocean")


class CheckTest(Base):
    def test_search_skips_readmes(self):
        # README matches turn every query into "awesome" lists and public-apis
        seen = []
        pa.http_get = lambda url, accept="application/json", auth=False: seen.append(url) or "{}"
        pa.github_search("ai slop writing skill")
        self.assertIn("in%3Aname%2Cdescription%2Ctopics%20", seen[0])
        self.assertNotIn("readme", seen[0])

    def test_full_check(self):
        pa.http_get = fake_get
        r = pa.check("ai slop writing skill", also=["remove ai tells"], now=NOW)
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["competitors"][0]["repo"], "acme/slop-stopper")
        # deduplicated across the two queries
        names = [c["repo"] for c in r["competitors"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(r["demand"]["hn_stories"], 3)  # deduped by objectID
        self.assertEqual(r["demand"]["hn_points"], 412 + 95 + 8)
        self.assertGreaterEqual(r["supply"]["score"], 50)
        self.assertIn(r["verdict"], ("RIDE THE WAVE, DIFFERENTLY", "DIFFERENTIATE OR CONTRIBUTE"))
        self.assertTrue(any(t["repo"] == "acme/slop-stopper" for t in r["trending_now"]))

    def test_render_markdown(self):
        pa.http_get = fake_get
        out = pa.render(pa.check("ai slop writing skill", now=NOW), now=NOW)
        self.assertIn("**Verdict:", out)
        self.assertIn("| [acme/slop-stopper]", out)
        self.assertIn("(archived)", out)
        self.assertIn("Hacker News", out)

    def test_json_serialises(self):
        pa.http_get = fake_get
        r = pa.check("ai slop writing skill", now=NOW)
        json.loads(json.dumps(r, default=pa._jsonable))

    def test_offline_degrades(self):
        pa.http_get = failing_get
        r = pa.check("anything", now=NOW)
        self.assertEqual(r["competitors"], [])
        self.assertTrue(r["errors"])
        self.assertEqual(r["verdict"], "INCOMPLETE")
        self.assertIn("Partial result", pa.render(r, now=NOW))

    def test_cli_exit_codes(self):
        pa.http_get = fake_get
        self.assertEqual(pa.main(["check", "ai slop", "--json"]), 0)
        pa.http_get = failing_get
        self.assertEqual(pa.main(["check", "ai slop"]), 2)
        self.assertEqual(pa.main(["trending"]), 2)


class DemoSvgTest(Base):
    def test_builds_svg(self):
        sys.path.insert(0, os.path.join(HERE, "..", "tools"))
        import make_demo_svg
        pa.http_get = fake_get
        r = json.loads(json.dumps(pa.check("ai slop", now=NOW), default=pa._jsonable))
        svg = make_demo_svg.build(r, sample=True)
        self.assertTrue(svg.startswith("<svg") and svg.endswith("</svg>"))
        self.assertIn("acme/slop-stopper", svg)
        self.assertIn("sample data", svg)


if __name__ == "__main__":
    unittest.main()
