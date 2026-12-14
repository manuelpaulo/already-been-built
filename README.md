# already-been-built

[![ci](https://github.com/manuelpaulo/already-been-built/actions/workflows/ci.yml/badge.svg)](https://github.com/manuelpaulo/already-been-built/actions/workflows/ci.yml)
![zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![python](https://img.shields.io/badge/python-3.8%2B-blue)
![license](https://img.shields.io/badge/license-MIT-lightgrey)
![works with](https://img.shields.io/badge/works%20with-Claude%20Code%20·%20Codex%20·%20Cursor%20·%20Gemini%20CLI%20·%20OpenCode-8a63d2)

**Already been built? Don't reinvent the wheel: check before your agent builds it.**

## In plain words

**The problem.** AI assistants make it easy to build things, so people
build a lot, and often the same thing already exists many times over.
Nobody checks first, because checking by hand is tedious.

**Why it matters.** You lose a day (or more) building something that is
already out there, maybe better and with users. Or you build something
nobody wanted.

**What this repo does.** Before your assistant builds something, it searches
GitHub, Hacker News and npm for you, counts how crowded the space is and
whether people asked for it, and gives you a clear verdict: build it, check
that people want it first, make it different or help an existing project, or
skip it.

**Who it is for.** Anyone with an idea who works with an AI assistant
(Claude Code, Codex, Cursor and others). It does not decide for you; it shows
what is already there so you can decide quickly.

## For developers

An agent skill for Claude Code, Codex, Cursor, Gemini CLI and OpenCode. Before
you (or your agent) spend a day building something, it searches GitHub,
GitHub Trending, Hacker News and npm, scores how crowded the space is and
whether anyone asked for it, and gives you a verdict you can act on.

```bash
npx skills add manuelpaulo/already-been-built
```

Then ask your agent: *"is a markdown-to-slides CLI worth building?"*, or just
ask it to build something new. It checks first.

<p align="center"><img src="docs/demo.svg" alt="already-been-built output: verdict, supply and demand scores, existing repos" width="760"></p>

## Why this exists

I asked an agent to find a project idea that would earn GitHub stars, then
build it. Every idea it came up with already existed, usually many times over:
at least nine skills that strip AI tells from writing, a run of "Claude Code
Wrapped" repos and npm packages every December, eight or more security
scanners for agent skills (NVIDIA, Cisco and Snyk each have one). It found
that out by hand, one search at a time.

So it built the tool it was missing. Agents are very good at building things
and very bad at noticing that the thing exists. `already-been-built` fixes the second
part.

## How it works

<p align="center"><img src="docs/how-it-works.svg" alt="Your idea goes to GitHub search, GitHub Trending, Hacker News and npm; the results become supply and demand scores; your agent reads the top competitors and gives a verdict" width="760"></p>

## What you get

<p align="center"><img src="docs/verdicts.svg" alt="Verdict matrix: low supply and high demand is BUILD, high supply and high demand is DIFFERENTIATE, low supply and low demand is VALIDATE FIRST, high supply and low demand is SKIP" width="560"></p>

- **A verdict**: `BUILD`, `VALIDATE FIRST`, `DIFFERENTIATE OR CONTRIBUTE`,
  `RIDE THE WAVE, DIFFERENTLY` or `SKIP OR USE EXISTING`, with the reason.
- **Supply score**: how crowded GitHub is. Matching repos, the biggest
  incumbent, how many projects passed 1k stars, and how many new ones got
  traction in the last 90 days.
- **Demand score**: did people care? Hacker News points across every phrasing
  you searched, plus existing npm packages.
- **Who already owns it**: the top projects with stars, age, last push and
  archived status, so you can tell a live incumbent from an abandoned one.
- **What is trending right now** in the same space.
- **Then your agent reads the top competitors** and their open issues, and
  tells you the angle they miss, or which one to just use.

## Install

**Any agent** (Claude Code, Codex, Cursor, Gemini CLI, OpenCode, and others
that read `SKILL.md`):

```bash
npx skills add manuelpaulo/already-been-built
```

**Claude Code plugin:**

```
/plugin marketplace add manuelpaulo/already-been-built
/plugin install already-been-built@already-been-built
```

**By hand:** copy `skills/already-been-built/` into `~/.claude/skills/`,
`~/.agents/skills/` or your agent's skills folder.

## Use it without an agent

It is one Python file with no dependencies (Python 3.8+).

```bash
python3 skills/already-been-built/scripts/already_been_built.py check "local llm router" --also "ollama proxy" "model gateway"
python3 skills/already-been-built/scripts/already_been_built.py trending --since weekly
python3 skills/already-been-built/scripts/already_been_built.py trending --since monthly --lang rust
python3 skills/already-been-built/scripts/already_been_built.py check "..." --json
```

`trending` also pulls out the themes of the moment, so you can see at a glance
that, say, half the list is agent skills.

## Rate limits and privacy

- Unauthenticated GitHub search allows 10 requests a minute. Set
  `GITHUB_TOKEN`, or be logged in with `gh`, for 30.
- It only reads public endpoints: `api.github.com`, `github.com/trending`,
  `hn.algolia.com` and `registry.npmjs.org`. No telemetry, no account, nothing
  uploaded. Your idea is sent to those search endpoints and nowhere else.
- If a source is unreachable you get a partial report that says what is
  missing, not a crash.

## How the scores work

Both scores are 0-100 and log-scaled, so the jump from 0 to 100 stars counts
as much as 10k to 100k.

| Supply part | Max |
|---|---:|
| Number of matching repos | 40 |
| Stars of the biggest one | 30 |
| Repos over 1k stars (5 each) | 20 |
| New repos with 50+ stars in 90 days (2.5 each) | 10 |

Demand is Hacker News story points (up to 85) plus npm packages (up to 15).

They are a heuristic, not a forecast. Search counts move with wording, which
is why the skill always searches several phrasings and then reads the actual
repos. The code is short: read `already_been_built.py` and change the weights if you
disagree.

## Make your own demo image

```bash
python3 skills/already-been-built/scripts/already_been_built.py check "your idea" --json > check.json
python3 tools/make_demo_svg.py check.json demo.svg
```

## Contributing

Ideas that would make the verdict better: more sources (PyPI, crates.io,
Product Hunt, Reddit), issue mining for competitor gaps, a GitHub Action that
comments on a new repo's first issue. Tests run offline:

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
