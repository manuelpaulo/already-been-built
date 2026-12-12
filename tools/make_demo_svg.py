#!/usr/bin/env python3
"""Turn a real `already_been_built.py check --json` result into docs/demo.svg.

    python3 skills/already-been-built/scripts/already_been_built.py check "ai slop writing skill" \
        --also "remove ai tells" --json > /tmp/check.json
    python3 tools/make_demo_svg.py /tmp/check.json docs/demo.svg

Pass --sample to label the image as sample data.
"""
import json
import sys
import textwrap
from xml.sax.saxutils import escape

COL = {"cmd": "#e6edf3", "v": "#f0b429", "d": "#9aa4b2", "h": "#e6edf3",
       "r": "#c9d1d9", "x": "#6b7280", "t": "#79c0ff"}


def k(n):
    return "%.1fk" % (n / 1000) if n >= 1000 else str(n)


def build(r, sample=False):
    s, d = r["supply"], r["demand"]
    cmd = 'already-been-built check "%s"' % r["queries"][0]
    if len(r["queries"]) > 1:
        cmd += " --also " + " ".join('"%s"' % q for q in r["queries"][1:])
    lines = [("cmd", cmd), (None, ""), ("v", "Verdict: " + r["verdict"])]
    for part in textwrap.wrap(r["why"], 62):
        lines.append(("d", part))
    lines += [(None, ""), ("bar_s", ""), ("bar_d", ""), (None, ""),
              ("d", "{:,} repos match · biggest {} ★ · {} over 1k ★ · {} new in 90 days".format(
                  s["total"], k(s["top_stars"]), s["over_1k"], s["fresh_90d"])),
              ("d", "Hacker News: {} stories, {:,} points · npm: {} packages".format(
                  d["hn_stories"], d["hn_points"], d["npm_packages"])),
              (None, ""), ("h", "Already exists")]
    for c in r["competitors"][:5]:
        if c.get("archived"):
            lines.append(("x", "  %-36s %7s ★  archived" % (c["repo"][:36], k(c["stars"]))))
        else:
            lines.append(("r", "  %-36s %7s ★  pushed %s" % (
                c["repo"][:36], k(c["stars"]), c.get("pushed") or "?")))
    if r.get("trending_now"):
        t = r["trending_now"][0]
        lines += [(None, ""), ("t", "Trending this week: %s +%s ★" % (t["repo"], k(t["gained"])))]

    W, lh, top = 860, 22, 58
    H = top + lh * len(lines) + 30
    title = "already-been-built · sample data" if sample else "already-been-built · " + r["checked_at"]
    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
         'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="14">' % (W, H, W, H),
         '<rect width="%d" height="%d" rx="12" fill="#0d1117"/>' % (W, H),
         '<circle cx="24" cy="22" r="6" fill="#ff5f57"/><circle cx="44" cy="22" r="6" fill="#febc2e"/>'
         '<circle cx="64" cy="22" r="6" fill="#28c840"/>',
         '<text x="%d" y="27" fill="#6b7280" text-anchor="middle" font-size="12">%s</text>' % (W // 2, escape(title))]
    for i, (kind, text) in enumerate(lines):
        y = top + i * lh
        if kind in ("bar_s", "bar_d"):
            label, score, color = (("Supply", s["score"], "#ff6b6b") if kind == "bar_s"
                                   else ("Demand", d["score"], "#7bd88f"))
            extra = "  " + s["label"] if kind == "bar_s" else ""
            o.append('<text x="24" y="%d" fill="%s">%s</text>' % (y, color, label))
            o.append('<rect x="100" y="%d" width="200" height="12" rx="3" fill="#21262d"/>' % (y - 11))
            o.append('<rect x="100" y="%d" width="%d" height="12" rx="3" fill="%s"/>' % (y - 11, round(score * 2), color))
            o.append('<text x="314" y="%d" fill="%s">%d%s</text>' % (y, color, score, escape(extra)))
        elif kind == "cmd":
            o.append('<text x="24" y="%d" fill="#7bd88f">$ <tspan fill="%s">%s</tspan></text>' % (y, COL["cmd"], escape(text)))
        elif kind:
            bold = ' font-weight="700"' if kind in ("v", "h") else ""
            o.append('<text x="24" y="%d" fill="%s"%s xml:space="preserve">%s</text>' % (y, COL[kind], bold, escape(text)))
    o.append("</svg>")
    return "\n".join(o)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 1
    with open(args[0], encoding="utf-8") as f:
        r = json.load(f)
    with open(args[1], "w", encoding="utf-8") as f:
        f.write(build(r, sample="--sample" in sys.argv))
    print("wrote " + args[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
