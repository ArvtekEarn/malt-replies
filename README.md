# malt-replies

A free Agent Skill for freelancers on [Malt](https://www.malt.com). Paste a client's message: you get a reply
draft in the client's language (FR, EN, ES, DE, NL, IT), the questions the brief is missing, a quote outline
(days × day rate, Malt fee, what you take home) and a warning when the message asks to move off Malt or looks
like a scam. You edit and send it yourself on Malt. Nothing is sent, scraped or automated.

Unofficial; not affiliated with Malt.

## Install
- **Any agent (Claude Code, Cursor, Codex…):** `npx skills add ArvtekEarn/malt-replies`
- **Claude Code plugin:** `/plugin install malt-replies --marketplace ArvtekEarn/arvtek-skills`
- **Claude Code (manual):** copy `skill/malt-replies/` to `~/.claude/skills/malt-replies/`.
- **Claude.ai (web, desktop app; Free plan too):** download [`malt-replies.zip`](https://github.com/ArvtekEarn/malt-replies/releases/latest/download/malt-replies.zip), then in Claude: Customize → Skills → **+** → Upload a skill. Code execution must be on (Settings → Capabilities). Paste your filled-in profile into the chat, or into a Project's instructions so it stays.
- Copy `profile.example.md` to `malt-profile.md` in your working folder and fill it in.

Then: "Here's a Malt message, help me answer: …"

## The checker alone
```
python3 skill/malt-replies/scripts/malt_check.py brief.txt --rate 550 --days 10 --fee 10
```
Stdlib only, offline. Tests: `python3 -m unittest discover tests`.

## License
MIT.
