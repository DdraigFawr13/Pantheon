#!/usr/bin/env node
// PreCompact hook (CTX-05, D-091 E7): asks the compaction summary to open with the checkpoint, so the
// agent updates HANDOFF, commits and pushes right after compaction, before any new work. No matcher:
// it runs on manual and auto compaction. Standalone, not through run(), so it doesn't touch last-call.
// Claude Code hooks docs (code.claude.com/docs/en/hooks, PreCompact, read 2026-12-04):
//   "When a PreCompact hook exits 0 and doesn't block, Claude Code uses its stdout as instructions
//    for the compaction summary."
//   "Claude Code discards a PreCompact hook's `systemMessage` and `continue` fields."
//   "Exit with code 2 to block compaction ... You can also block by returning JSON with "decision": "block"."
// So the reminder can't reach the agent before compaction, only through the summary. It never blocks:
// a skipped auto-compaction lets the session grow to the hard limit.
// Logs one line to <git common dir>/ai-master/guards.jsonl. Always exits 0.
// Synced from AI-Master-Instructions (hook/guards); edit it there.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const TEXT =
  'Start the summary with: before any new work, update HANDOFF, commit and push, then tell the user to start a fresh session (CTX-05). ' +
  'Keep the current phase, milestone and slice ids, the branch and PR, and anything not yet in HANDOFF.\n';

process.stdout.write(TEXT);

try {
  let input = {};
  try {
    input = JSON.parse(fs.readFileSync(0, 'utf8')) ?? {};
  } catch {
    // Bad input: the instructions above still apply.
  }
  const cwd = typeof input.cwd === 'string' && input.cwd ? input.cwd : process.env.CLAUDE_PROJECT_DIR || process.cwd();
  const git = (args, dir) => execFileSync('git', args, { cwd: dir, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 2000 }).trim();
  const root = git(['rev-parse', '--show-toplevel'], cwd);
  const dir = path.resolve(root, git(['rev-parse', '--git-common-dir'], root), 'ai-master');
  fs.mkdirSync(dir, { recursive: true });
  const line = {
    ts: new Date().toISOString(),
    session_id: input.session_id ?? null,
    agent_id: input.agent_id ?? null,
    agent_type: input.agent_type ?? null,
    event: 'PreCompact',
    check: 'compact.checkpoint',
    rule: 'CTX-05',
    mode: 'warn',
    outcome: 'warn',
    detail: `trigger ${input.trigger ?? 'unknown'}`,
  };
  fs.appendFileSync(path.join(dir, 'guards.jsonl'), JSON.stringify(line) + '\n');
} catch {
  // Logging is best effort: no git repo or no write access.
}
process.exitCode = 0;
