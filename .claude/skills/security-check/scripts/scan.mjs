#!/usr/bin/env node
// Security scans for the security-check skill (step 2). Prints one Markdown table, | Scan | Result | Findings |, and exits 0:
// it is a report, not a gate. Findings name a path, a pattern, rule or package, never a matched secret (SAFE-02).
//   node .claude/skills/security-check/scripts/scan.mjs [repo dir]   (default: the current directory)
// Result is ok, findings, not installed (tool not on PATH), skipped (nothing to scan) or failed (the tool errored; see Findings).
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { KEY_PATTERNS } from './patterns.mjs';

const dir = path.resolve(process.argv[2] ?? '.');
const HISTORY = 500; // commits of `git log -p` read
const FILE_LIMIT = 1024 * 1024; // bytes of each tracked file read
const SHOW = 20; // findings listed per row

const sh = (cmd, args, opts = {}) => spawnSync(cmd, args, { cwd: dir, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024, ...opts });
const onPath = (name) => (process.env.PATH ?? '').split(path.delimiter).some((d) => d && fs.existsSync(path.join(d, name)));
const names = (line) => [...new Set(KEY_PATTERNS.filter(([, re]) => re.test(line)).map(([n]) => n))];
const cell = (s) => s.replace(/\|/g, '\\|').replace(/\n/g, ' ');

function result(findings) {
  if (!findings.length) return ['ok', ''];
  const more = findings.length > SHOW ? `; ${findings.length - SHOW} more` : '';
  return ['findings', findings.slice(0, SHOW).join('; ') + more];
}

function keysInFiles() {
  const ls = sh('git', ['ls-files', '-z']);
  if (ls.status !== 0) return ['failed', 'not a git repo'];
  const hits = [];
  for (const rel of ls.stdout.split('\0').filter(Boolean)) {
    const f = path.join(dir, rel);
    let text;
    try {
      if (!fs.statSync(f).isFile()) continue;
      const fd = fs.openSync(f, 'r');
      const buf = Buffer.alloc(Math.min(fs.fstatSync(fd).size, FILE_LIMIT));
      fs.readSync(fd, buf, 0, buf.length, 0);
      fs.closeSync(fd);
      if (buf.includes(0)) continue; // binary
      text = buf.toString('utf8');
    } catch {
      continue;
    }
    text.split('\n').forEach((line, i) => {
      for (const n of names(line)) hits.push(`${rel}:${i + 1} ${n}`);
    });
  }
  return result(hits);
}

function keysInHistory() {
  const log = sh('git', ['log', '-p', `-n${HISTORY}`, '--no-color', '--no-ext-diff', '--no-textconv', '--format=commit %h']);
  if (log.status !== 0) return log.stderr.includes('does not have any commits') ? ['skipped', 'no commits'] : ['failed', 'not a git repo'];
  const hits = new Set();
  let commit = '';
  let file = '';
  for (const line of log.stdout.split('\n')) {
    if (line.startsWith('commit ')) commit = line.slice(7);
    else if (line.startsWith('+++ ')) file = line.startsWith('+++ b/') ? line.slice(6) : '';
    else if (line.startsWith('+') && file) for (const n of names(line)) hits.add(`${file} (${commit}) ${n}`);
  }
  return result([...hits]);
}

function npmAudit() {
  if (!fs.existsSync(path.join(dir, 'package-lock.json'))) return ['skipped', 'no package-lock.json'];
  if (!onPath('npm')) return ['not installed', ''];
  const r = sh('npm', ['audit', '--omit=dev', '--json']);
  let data;
  try {
    data = JSON.parse(r.stdout);
  } catch {
    return ['failed', `npm audit exited ${r.status} with no JSON`];
  }
  if (data.error) return ['failed', cell(String(data.error.summary ?? data.error.code ?? 'npm audit error'))];
  const hits = Object.values(data.vulnerabilities ?? {}).map((v) => {
    const ids = (v.via ?? []).filter((x) => typeof x === 'object' && x.url).map((x) => x.url.split('/').pop());
    return `${v.name} (${v.severity})${ids.length ? ' ' + [...new Set(ids)].join(', ') : ''}`;
  });
  return result(hits);
}

function gitleaks() {
  if (!onPath('gitleaks')) return ['not installed', ''];
  const report = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'scan-')), 'gitleaks.json');
  // --redact keeps secrets out of its own output; the report is read only for file, line and rule.
  const r = sh('gitleaks', ['detect', '--no-banner', '--redact', '--report-format', 'json', '--report-path', report, '--source', dir]);
  let leaks = [];
  try {
    leaks = JSON.parse(fs.readFileSync(report, 'utf8'));
  } catch {
    if (r.status !== 0) return ['failed', `gitleaks exited ${r.status}`];
  } finally {
    fs.rmSync(path.dirname(report), { recursive: true, force: true });
  }
  return result([...new Set(leaks.map((l) => `${l.File}:${l.StartLine} ${l.RuleID}`))]);
}

function osvScanner() {
  if (!onPath('osv-scanner')) return ['not installed', ''];
  const r = sh('osv-scanner', ['--format', 'json', '-r', '.']);
  let data;
  try {
    data = JSON.parse(r.stdout);
  } catch {
    return r.status === 0 ? ['ok', ''] : ['failed', `osv-scanner exited ${r.status}`];
  }
  const hits = (data.results ?? []).flatMap((res) =>
    (res.packages ?? []).map((p) => `${p.package?.name} ${p.package?.version} ${(p.vulnerabilities ?? []).map((v) => v.id).join(', ')}`.trim()));
  return result([...new Set(hits)]);
}

const rows = [
  ['Key patterns (files)', keysInFiles()],
  [`Key patterns (history)`, keysInHistory()],
  ['npm audit', npmAudit()],
  ['gitleaks', gitleaks()],
  ['osv-scanner', osvScanner()],
];
console.log('| Scan | Result | Findings |');
console.log('|---|---|---|');
for (const [name, [res, findings]] of rows) console.log(`| ${name} | ${res} | ${cell(findings)} |`);
