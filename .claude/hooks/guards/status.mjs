#!/usr/bin/env node
// "Are the guards on?" Run `node .claude/hooks/guards/status.mjs` (here: core/hooks/guards/status.mjs).
// Every guard hook call touches <git common dir>/ai-master/last-call, and the PreToolUse hook of this
// very Bash call is one, so a fresh file means repo hooks run here. Repo hooks don't run in cloud
// sessions with more than one repo or in project threads (D-090). Another session on the same clone
// can also make it read on: it answers "do hooks run here", not "in this session".
// Synced from AI-Master-Instructions (hook/guards); edit it there.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const FRESH_MS = 30_000;
const git = (args, cwd) => {
  try {
    return execFileSync('git', args, { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 2000 }).trim();
  } catch {
    return null;
  }
};

const root = git(['rev-parse', '--show-toplevel'], process.cwd());
const common = root && git(['rev-parse', '--git-common-dir'], root);
if (!common) {
  process.stdout.write('guards unknown: not a git repo\n');
} else {
  let age = Infinity;
  try {
    age = Date.now() - fs.statSync(path.resolve(root, common, 'ai-master', 'last-call')).mtimeMs;
  } catch {
    // No hook has ever run in this clone.
  }
  process.stdout.write(
    age < FRESH_MS
      ? 'guards on\n'
      : "guards off: no hook ran; repo hooks don't run when a session has more than one repo. Start a session with this repo alone\n",
  );
}
