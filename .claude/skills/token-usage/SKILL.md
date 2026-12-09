---
name: token-usage
description: Show how many tokens have been used overall in Claude Code (all sessions, per project, per model, per day). Use when the user asks about token usage, spend, or "how many tokens have I used".
---

# Token usage

Run the bundled script and show its output to the user as-is:

```bash
python3 "$CLAUDE_PROJECT_DIR/.claude/skills/token-usage/tokens.py" $ARGUMENTS
```

Options (pass through from the user's request):
- `--days N` — only the last N days
- `--by project|model|day` — breakdown table (default: model)
- `--dir PATH` — another transcripts folder (default `~/.claude/projects`)

It reads the `usage` blocks in Claude Code's local session transcripts
(`~/.claude/projects/**/*.jsonl`), counts each API message once, and totals
input, output, cache-write and cache-read tokens. Only sessions whose
transcripts exist on this machine are counted; claude.ai chat usage is not.
