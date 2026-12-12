---
name: already-been-built
description: Check whether a project idea already exists before building it. Use before starting any new project, library, CLI, app, agent skill or MCP server, and whenever the user asks "does this exist?", "is this a good idea?", "what should I build?", "find me a gap", "will this get stars?" or "what's trending on GitHub?". Searches GitHub, GitHub Trending, Hacker News and npm, then gives a verdict with evidence.
---

# already-been-built

You are about to spend hours building something. Spend one minute finding out
whether it already exists, who owns the space, and whether anyone asked for it.

## When to run it

- The user asks you to build a new tool, library, CLI, app, skill or MCP server
  from scratch. Run a check first, quietly, then mention the result in one or
  two lines before you start. If the verdict is SKIP OR USE EXISTING, stop and
  ask whether they want to use the existing project instead.
- The user asks if an idea is good, original, or worth building.
- The user wants ideas: run `trending` first, then `check` the 2-3 most
  promising gaps.

Do not run it for edits to an existing project, for one-off scripts, or when
the user has said they are building it anyway (for learning, for fun, in-house).

## How

The script has no dependencies. It lives next to this file.

```bash
python3 scripts/already_been_built.py check "<idea in 3-6 words>" --also "<phrasing 2>" "<phrasing 3>"
python3 scripts/already_been_built.py trending --since weekly            # or daily, monthly
python3 scripts/already_been_built.py trending --since weekly --lang python
```

Add `--json` when you want to process the result yourself.

**Always search 2-4 phrasings.** People name the same thing differently:
"markdown to slides", "md presentation cli", "slides from markdown". Use the
words a user would type into GitHub search, not your internal description.

If you hit a rate limit, tell the user to set `GITHUB_TOKEN` or run
`gh auth login`. Do not loop retrying.

## Then do the part a script cannot

1. **Read the top 3 competitors.** Open their READMEs (`gh repo view owner/repo`,
   or fetch the GitHub page). Note what each does well and what it skips.
   Check open issues for repeated complaints: those are the gaps.
2. **Weigh freshness.** A 40k-star repo with no push in a year is a weaker
   incumbent than a 2k-star repo shipping weekly. Archived repos are openings.
3. **Give a verdict the user can act on**, using the script's verdict as the
   starting point:

   - **BUILD**: say why the gap exists and what the first version should do.
   - **VALIDATE FIRST**: nobody built it, but nobody asked either. Suggest the
     cheapest test (a post, a landing page, asking 3 people).
   - **DIFFERENTIATE OR CONTRIBUTE / RIDE THE WAVE, DIFFERENTLY**: name 2-3
     concrete angles the incumbents miss (a platform, a speed, a format, a
     price, a workflow). If none is convincing, recommend contributing.
   - **SKIP OR USE EXISTING**: name the project to use and how to install it.

4. Keep the report short: verdict, the scores, the 3-5 most relevant existing
   projects with one line each, and your recommendation. Link every project.

## Reading the scores

- **Supply (0-100)**: how crowded GitHub is. Combines matching repo count,
  stars of the biggest project, number of projects over 1k stars, and new
  projects with traction in the last 90 days. Under 25 is blue ocean, 75+
  is red ocean.
- **Demand (0-100)**: did people care when this came up? Hacker News story
  points across your phrasings, plus how many npm packages exist.
- **Trending now**: repos on this week's GitHub Trending that overlap your
  idea. A crowded space with several fresh entrants is a wave you can ride
  with a sharp angle. A crowded space with no fresh entrants is settled.

The scores are a heuristic, not a forecast. Say so if the user treats them as
one. Search counts depend on wording, so always look at the actual repos.

See `references/playbook.md` for what tends to earn stars once you build.
