# Paper results extractor

Claude starts in `$OP_AGENT_DIR`. Read `$OP_AGENT_DIR/inputs/PROMPT.md`
and follow `$OP_AGENT_DIR/.claude/skills/extract-results/SKILL.md`.
Ask for missing source materials or scope if needed.

Treat `$OP_AGENT_DIR/inputs/` as read-only. Keep sources, scripts, notes and outputs in
the active run directory `$OP_RUN_DIR` (`$OP_RUN_ID`). Do not inspect the port,
its scores, the evaluation suite or other agents' files. Do not compare results or tune the port.

For a correction round, use only feedback the user provides in
`$OP_AGENT_DIR/inputs/FEEDBACK.md`. Preserve the original extraction. Do not publish or upload files.
