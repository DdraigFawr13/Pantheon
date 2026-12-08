#!/usr/bin/env node
// User-level PreToolUse hook for the owner's PC (docs/specs/autonomous-runs.md, "PC hook"; D-095).
// In a repo whose .claude/settings.json runs the project guards it does nothing: those run instead.
// Elsewhere, or outside git, it runs the safety floor (secrets.*, git.*, tests.*, pentest.scope;
// not deploy.first, A4) and writes no state. Fails open. Installed by scripts/install-user-hooks.mjs;
// unused in projects. Synced from AI-Master-Instructions (hook/guards).
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const PROJECT_GUARDS = 'hooks/guards/pre-tool-use.mjs';

/** The git root of dir, or dir itself outside git. */
function rootOf(dir) {
  try {
    return path.resolve(execFileSync('git', ['rev-parse', '--show-toplevel'], { cwd: dir, encoding: 'utf8', timeout: 2000, stdio: ['ignore', 'pipe', 'ignore'] }).trim());
  } catch {
    return dir;
  }
}

/** Whether <root>/.claude/settings.json has a hook command that runs the project guards. */
export function hasProjectGuards(root) {
  let settings;
  try {
    settings = JSON.parse(fs.readFileSync(path.join(root, '.claude/settings.json'), 'utf8'));
  } catch {
    return false;
  }
  return Object.values(settings?.hooks ?? {}).some((entries) =>
    Array.isArray(entries) && entries.some((e) => (e?.hooks ?? []).some((h) => typeof h?.command === 'string' && h.command.includes(PROJECT_GUARDS))));
}

try {
  const text = fs.readFileSync(0, 'utf8');
  let cwd = process.cwd();
  try {
    const input = JSON.parse(text);
    if (typeof input?.cwd === 'string' && input.cwd) cwd = input.cwd;
  } catch {
    // main reports input that is not JSON.
  }
  if (!hasProjectGuards(rootOf(cwd))) {
    const { main } = await import('./lib.mjs');
    const { FLOOR_PRE_TOOL_USE, urls } = await import('./modules.mjs');
    // No CLAUDE_PROJECT_DIR: the root comes from the input's cwd.
    const env = { ...process.env };
    delete env.CLAUDE_PROJECT_DIR;
    await main('PreToolUse', urls(FLOOR_PRE_TOOL_USE), { text, skip: ['deploy.first'], quiet: true, env });
  }
} catch (err) {
  const line = String(err?.message ?? err).split('\n')[0];
  process.stdout.write(JSON.stringify({ systemMessage: `ai-master-guard error: ${line}; check skipped` }));
}
process.exitCode = 0;
