# What tends to earn stars

Patterns seen on GitHub Trending through late 2026. Use them to shape a
verdict, not as a guarantee.

## The idea

- **Names a pain people already complain about.** "AI-generated UIs all look
  the same." "My agent says tests pass when it never ran them." If the README's
  first line needs explaining, the idea is not sharp enough yet.
- **One job, done completely.** Single-purpose repos outperform toolkits at
  launch. Toolkits win later, by accumulation.
- **Works where people already are.** In 2026 that means one install line for
  Claude Code, Codex, Cursor, Gemini CLI and OpenCode (`npx skills add owner/repo`),
  not a new app to learn.
- **Shows a result in under a minute.** Something visible: a score, a report,
  a before/after, a card people screenshot.
- **Timing.** Year-end recaps in December, new-model tooling in the week a
  model ships, local inference when a new GPU lands. A crowded space with
  fresh entrants (already-been-built's "trending now") is a wave you can ride.

## The repo

- First screen of the README: one-sentence promise, install line, a picture
  of the output. Everything else goes below.
- A demo GIF or image beats three paragraphs.
- Six to ten GitHub topics with the words people search: the agents it works
  with, the problem, the category.
- MIT license, no signup, no API key for the first run, works offline where
  it can.
- Tests and CI, so the first careful reader trusts it.

## The launch

- Post where the audience is, written for that place: Show HN (plain, technical,
  trade-offs), r/ClaudeAI and r/LocalLLaMA (what it does for them), X (the
  picture, one line, the link).
- Tell the true story of why you built it. It travels further than features.
- Reply to every comment in the first hours. Fix the first bug report the
  same day and say so in the thread.
- Ask curated "awesome" lists to include it once it has a few real users.
