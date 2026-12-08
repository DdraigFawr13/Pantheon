#!/usr/bin/env node
// User-level SessionStart hook for the owner's PC (docs/specs/autonomous-runs.md, "PC hook"; D-095 A5).
// In a git repo with no .ai-master.json whose origin is on GitHub under an owner listed in ../owners,
// it asks Claude to set the project mode first. Otherwise, and on any error, it prints nothing.
// Installed by scripts/install-user-hooks.mjs; unused in projects. Synced from AI-Master-Instructions (hook/guards).
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const MODE_PROMPT = 'No project mode is set: ask the owner Rapid, Prototype or Full before anything else (WS-09).';
const OWNER_RE = /github\.com[:/]([^/]+)\//i;
const here = fileURLToPath(import.meta.url);

const git = (args, cwd) => execFileSync('git', args, { cwd, encoding: 'utf8', timeout: 2000, stdio: ['ignore', 'pipe', 'ignore'] }).trim();

/** The mode prompt's hook output for cwd, or '' when it doesn't apply. Throws on errors. */
export function sessionStart(cwd, ownersFile = path.join(path.dirname(here), '..', 'owners')) {
  const root = git(['rev-parse', '--show-toplevel'], cwd);
  if (fs.existsSync(path.join(root, '.ai-master.json'))) return '';
  const owner = git(['remote', 'get-url', 'origin'], root).match(OWNER_RE)?.[1]?.toLowerCase();
  if (!owner) return '';
  const owners = fs.readFileSync(ownersFile, 'utf8').split(/\r?\n/).map((l) => l.trim().toLowerCase()).filter(Boolean);
  if (!owners.includes(owner)) return '';
  return JSON.stringify({ hookSpecificOutput: { hookEventName: 'SessionStart', additionalContext: MODE_PROMPT } });
}

const isEntry = () => {
  try {
    return fs.realpathSync(process.argv[1] ?? '') === fs.realpathSync(here);
  } catch {
    return false;
  }
};

if (isEntry()) {
  try {
    let cwd = process.cwd();
    try {
      const input = JSON.parse(fs.readFileSync(0, 'utf8'));
      if (typeof input?.cwd === 'string' && input.cwd) cwd = input.cwd;
    } catch {
      // No usable input: use the process's cwd.
    }
    const out = sessionStart(cwd);
    if (out) process.stdout.write(out);
  } catch {
    // Outside git, no origin, no owners file: no prompt.
  }
  process.exitCode = 0;
}
