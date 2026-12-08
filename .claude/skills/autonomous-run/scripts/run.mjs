#!/usr/bin/env node
// The autonomous-run skill's run record script: queue, init, status, scope and check.
// Node built-ins only. Each command returns { code, lines } so tests can import it; the CLI runs
// only when this file is the entry point.
//
//   node run.mjs queue <spec> --milestone P<n>.M<n>
//   node run.mjs init <spec> --milestone P<n>.M<n> [--slices <n>] [--hours <n>] [--now <iso>]
//   node run.mjs status <record> [--now <iso>]
//   node run.mjs scope <spec> <slice-id> <base> <head>
//   node run.mjs check <record>

import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const TEMPLATE = path.join(HERE, '..', 'assets', 'run.md');

// Claude Code permission rules a run may never grant (A1): pushes, PR operations, deletes, force, any Bash.
export const REFUSED = /^Bash\((\*|(git|gh|rm)\b)|--force/i;

const fail = (...lines) => ({ code: 1, lines });
const ok = (...lines) => ({ code: 0, lines });

/** The ISO 8601 UTC time to the second. */
const iso = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z');

/** The `- **Name:** value` field of a Markdown file, or null when the line is missing. */
function field(text, name) {
  const m = text.match(new RegExp(`^- \\*\\*${name}:\\*\\*[ \\t]*(.*)$`, 'm'));
  return m ? m[1].trim() : null;
}

/** Cells of a table row, split on unescaped `|` only. */
export function cells(line) {
  const parts = line.trim().split(/(?<!\\)\|/);
  return parts.slice(1, parts.length - 1).map((c) => c.trim());
}

/** The body of a `## <name>` section, up to the next `## ` heading. */
function section(text, name) {
  const lines = text.split('\n');
  const start = lines.findIndex((l) => l.trim() === `## ${name}`);
  if (start < 0) return null;
  const end = lines.findIndex((l, i) => i > start && /^## /.test(l));
  return lines.slice(start + 1, end < 0 ? lines.length : end);
}

/** Header and rows of the first table in a section, each row as { header: cell }. */
function table(lines) {
  if (!lines) return { header: [], rows: [] };
  const rows = lines.filter((l) => l.trim().startsWith('|'));
  if (!rows.length) return { header: [], rows: [] };
  const header = cells(rows[0]);
  const body = rows.slice(1).filter((l) => !/^\|[\s\-:|]+\|$/.test(l.trim()));
  return { header, rows: body.map((l) => Object.fromEntries(cells(l).map((c, i) => [header[i] ?? `#${i}`, c]))) };
}

// ---------- queue ----------

/** Slices of one milestone in heading order: { id, waits: [ids], held: text|null }. */
function slices(text, milestone) {
  const lines = text.split('\n');
  const named = lines.some((l) => /^###\s+P\d+\.M\d+\.S\d+\b/.test(l));
  const out = [];
  let cur = null;
  let inWaits = false;
  for (const line of lines) {
    const h = line.match(/^#{1,6}\s+(?:(P\d+\.M\d+)\.)?(S\d+)\b/);
    if (/^#{1,6}\s/.test(line)) {
      inWaits = false;
      cur = null;
      if (h && line.startsWith('### ') && (named ? h[1] === milestone : !h[1])) {
        cur = { id: `${milestone}.${h[2]}`, waits: [], held: null };
        out.push(cur);
      }
      continue;
    }
    if (!cur) continue;
    const f = line.match(/^\s*- \*\*([^*]+):\*\*(.*)$/);
    if (f) {
      inWaits = f[1].trim() === 'Waits on';
      if (inWaits) waitsLine(cur, f[2], milestone);
      continue;
    }
    if (inWaits) waitsLine(cur, line, milestone);
  }
  return out;
}

/** Read one line of a Waits on field: slice ids before any `needs:`, the need after it. */
function waitsLine(slice, line, milestone) {
  const at = line.search(/needs:/i);
  const ids = at < 0 ? line : line.slice(0, at);
  if (at >= 0) {
    const need = line.slice(at + 'needs:'.length).trim().replace(/[;,.]+$/, '').trim();
    if (need) slice.held = slice.held ? `${slice.held}; ${need}` : need;
  }
  for (const m of ids.matchAll(/(?<![\w.])(?:(P\d+\.M\d+)\.)?(S\d+)(?!\w)/g)) {
    if (m[1] && m[1] !== milestone) continue; // another milestone: outside the run
    const id = `${milestone}.${m[2]}`;
    // A slice naming itself is prose ("so S4 may run before it"), never a wait.
    if (id !== slice.id && !slice.waits.includes(id)) slice.waits.push(id);
  }
}

/** Order slices so each comes after those it waits on; ties keep heading order. */
function order(list) {
  const ids = new Set(list.map((s) => s.id));
  for (const s of list) for (const w of s.waits) if (!ids.has(w)) return { error: `unknown slice ${w} in ${s.id} Waits on` };
  const done = new Set();
  const out = [];
  while (out.length < list.length) {
    const next = list.find((s) => !done.has(s.id) && s.waits.every((w) => done.has(w)));
    if (!next) {
      const left = list.filter((s) => !done.has(s.id)).map((s) => s.id);
      return { error: `cycle in Waits on: ${left.join(', ')}` };
    }
    done.add(next.id);
    out.push(next);
  }
  return { list: out };
}

function readQueue(specPath, milestone) {
  if (!milestone || !/^P\d+\.M\d+$/.test(milestone)) return { error: 'give --milestone P<n>.M<n>' };
  let text;
  try {
    text = fs.readFileSync(specPath, 'utf8');
  } catch {
    return { error: `cannot read spec: ${specPath}` };
  }
  const st = field(text, 'Status');
  if (!st || !/^Approved\b/.test(st)) return { error: `spec not approved: ${st ?? '(no Status line)'}` };
  const list = slices(text, milestone);
  if (!list.length) return { error: `no slices for ${milestone}` };
  return order(list);
}

const queueLine = (s) => `${s.id} waits on ${s.waits.length ? s.waits.join(', ') : '-'}${s.held ? ` held: ${s.held}` : ''}`;

export function queue(specPath, milestone) {
  const q = readQueue(specPath, milestone);
  return q.error ? fail(q.error) : ok(...q.list.map(queueLine));
}

// ---------- init ----------

function gitRoot(cwd) {
  try {
    return execFileSync('git', ['rev-parse', '--show-toplevel'], { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return cwd;
  }
}

/** The project's `## Autonomous runs` section: { cap: {slices, hours}, allowed: [rules] }, or null. */
export function readSection(agentsText) {
  const body = section(agentsText, 'Autonomous runs');
  if (!body) return null;
  const capLine = body.map((l) => l.match(/^\s*- Cap:\s*(.+)$/)).find(Boolean);
  const cap = { slices: 3, hours: 8 };
  if (capLine) {
    const s = capLine[1].match(/(\d+)\s+slices?/i);
    const h = capLine[1].match(/(\d+(?:\.\d+)?)\s+hours?/i);
    cap.slices = s ? Number(s[1]) : 0;
    if (h) cap.hours = Number(h[1]);
  }
  const allowed = body.map((l) => l.match(/^\s*- Allowed:\s*(.+?)\s*$/)).filter(Boolean).map((m) => m[1]);
  return { cap, allowed };
}

const capText = ({ slices: s, hours: h }) => (s > 0 ? `${s} slices or ${h} hours` : `${h} hours`);

export function init(specPath, milestone, { slices: sl, hours: hr, now, cwd = process.cwd() } = {}) {
  const root = gitRoot(cwd);
  const spec = path.resolve(cwd, specPath);
  const q = readQueue(spec, milestone);
  if (q.error) return fail(q.error);
  let agents = '';
  try {
    agents = fs.readFileSync(path.join(root, 'AGENTS.md'), 'utf8');
  } catch {}
  const sec = readSection(agents);
  if (!sec) return fail('no ## Autonomous runs section in AGENTS.md');
  const refused = sec.allowed.filter((a) => REFUSED.test(a));
  if (refused.length) return fail(...refused.map((a) => `refused permission: ${a}`));
  const cap = { ...sec.cap };
  if (sl !== undefined) {
    if (!/^\d+$/.test(String(sl))) return fail('--slices must be a whole number (0 means hours only)');
    cap.slices = Number(sl);
  }
  if (hr !== undefined) {
    if (!(Number(hr) > 0)) return fail('--hours must be over 0');
    cap.hours = Number(hr);
  }
  const t = now ? Date.parse(now) : Date.now();
  if (Number.isNaN(t)) return fail(`bad --now: ${now}`);
  const started = iso(t);
  const date = started.slice(0, 10);

  const rows = q.list.map((s) => `| ${s.id} | ${s.waits.length ? s.waits.join(', ') : '-'} |  |  | ${s.held ? `Held: ${esc(s.held)}` : 'queued'} |  |`);
  const values = {
    Status: 'Running',
    Started: started,
    Cap: capText(cap),
    Spec: path.relative(root, spec).split(path.sep).join('/'),
    Permissions: sec.allowed.length ? sec.allowed.join(', ') : 'none',
    Halt: '',
    Stop: '',
  };
  let text = fs.readFileSync(TEMPLATE, 'utf8').replace(/^# Run .*$/m, `# Run ${milestone} ${date}`);
  for (const [k, v] of Object.entries(values)) text = text.replace(new RegExp(`^- \\*\\*${k}:\\*\\*.*$`, 'm'), `- **${k}:**${v ? ` ${v}` : ''}`);
  text = text.replace(/(\| Slice \| Waits on \|[^\n]*\n\|[-|]+\|\n)/, `$1${rows.map((r) => `${r}\n`).join('')}`);

  const dir = path.join(root, 'docs', 'runs');
  fs.mkdirSync(dir, { recursive: true });
  let name = `${date}-${milestone}.md`;
  for (let n = 2; fs.existsSync(path.join(dir, name)); n++) name = `${date}-${milestone}-${n}.md`;
  fs.writeFileSync(path.join(dir, name), text);
  return ok(`docs/runs/${name}`);
}

/** A `|` inside a cell is written `\|`. */
const esc = (s) => s.replace(/(?<!\\)\|/g, '\\|');

// ---------- status ----------

function readRecord(file) {
  const text = fs.readFileSync(file, 'utf8');
  const capText = field(text, 'Cap') ?? '';
  const s = capText.match(/(\d+)\s+slices?/i);
  const h = capText.match(/(\d+(?:\.\d+)?)\s+hours?/i);
  const rows = table(section(text, 'Slices')).rows.map((r) => ({
    id: r.Slice,
    waits: (r['Waits on'] ?? '').split(/[,\s]+/).filter((w) => w && w !== '-'),
    state: r.State ?? '',
  }));
  return {
    text,
    status: field(text, 'Status'),
    started: Date.parse(field(text, 'Started') ?? ''),
    cap: { slices: s ? Number(s[1]) : 0, hours: h ? Number(h[1]) : 0 },
    halt: field(text, 'Halt') ?? '',
    rows,
  };
}

const kind = (state) => state.split(':')[0].trim().toLowerCase();

export function status(file, { now } = {}) {
  let r;
  try {
    r = readRecord(file);
  } catch {
    return fail(`cannot read record: ${file}`);
  }
  const t = now ? Date.parse(now) : Date.now();
  if (Number.isNaN(t)) return fail(`bad --now: ${now}`);
  if (Number.isNaN(r.started)) return fail('record has no valid Started time');
  if (!(r.cap.hours > 0)) return fail('record has no hours cap');

  const byId = new Map(r.rows.map((x) => [x.id, x]));
  const merged = r.rows.filter((x) => kind(x.state) === 'merged');
  const building = r.rows.filter((x) => kind(x.state) === 'building');
  const hours = (t - r.started) / 3600000;
  const ready = (x) => kind(x.state) === 'queued' && x.waits.every((w) => kind(byId.get(w)?.state ?? '') === 'merged');

  let first;
  if (r.halt) first = `stop: halt ${r.halt}`;
  else if (r.cap.slices > 0 && merged.length >= r.cap.slices) first = `stop: cap slices ${merged.length}/${r.cap.slices}`;
  else if (hours >= r.cap.hours) first = `stop: cap hours ${hours.toFixed(1)}/${r.cap.hours}`;
  else if (r.rows.length && merged.length === r.rows.length) first = 'stop: done';
  else if (!r.rows.some(ready) && !building.length && r.rows.some((x) => ['parked', 'blocked', 'held'].includes(kind(x.state))))
    first = 'stop: rest parked';
  else first = 'continue';

  const lines = [first];
  // Queued (or already Blocked) slices that wait, directly or through others, on a parked slice.
  const parkedBehind = (id, seen = new Set()) => {
    if (seen.has(id)) return null;
    seen.add(id);
    for (const w of byId.get(id)?.waits ?? []) {
      const dep = byId.get(w);
      if (!dep) continue;
      if (kind(dep.state) === 'parked') return w;
      const deeper = parkedBehind(w, seen);
      if (deeper) return deeper;
    }
    return null;
  };
  for (const x of r.rows) {
    if (!['queued', 'blocked'].includes(kind(x.state))) continue;
    const p = parkedBehind(x.id);
    if (p) lines.push(`blocked ${x.id} by ${p}`);
  }
  if (first.startsWith('stop: cap hours')) {
    const deadline = r.started + (r.cap.hours + 1) * 3600000;
    for (const x of building) lines.push(`merge by ${iso(deadline)} ${x.id}`);
    if (t > deadline) for (const x of building) lines.push(`park ${x.id} grace over`);
  }
  if (first.startsWith('stop: cap slices')) for (const x of building) lines.push(`park ${x.id} grace over`);
  return ok(...lines);
}

// ---------- scope ----------

// A copy of globToRegExp, normalise and matches from core/hooks/guards/glob.mjs: the skill and hook
// folders sit apart in a synced project, so nothing is imported from there. A test runs one pattern
// table through both copies.
const globCache = new Map();

export function globToRegExp(pattern) {
  if (globCache.has(pattern)) return globCache.get(pattern);
  const p = pattern.replace(/^\.\//, '');
  let re = '';
  for (let i = 0; i < p.length; i++) {
    const c = p[i];
    if (c === '*' && p[i + 1] === '*') {
      if (p[i + 2] === '/') {
        re += '(?:[^/]+/)*';
        i += 2;
      } else {
        re += '.*';
        i += 1;
      }
    } else if (c === '*') re += '[^/]*';
    else if (c === '?') re += '[^/]';
    else re += c.replace(/[.+^${}()|[\]\\]/g, '\\$&');
  }
  const out = new RegExp(p.includes('/') ? `^${re}$` : `^(?:.*/)?${re}$`);
  globCache.set(pattern, out);
  return out;
}

export function normalise(rel) {
  if (typeof rel !== 'string' || !rel) return null;
  let p = rel.replace(/\\/g, '/');
  while (p.startsWith('./')) p = p.slice(2);
  p = p.replace(/\/+$/, '');
  if (!p || p === '.' || p.startsWith('/') || p === '..' || p.startsWith('../')) return null;
  return p;
}

export function matches(pattern, rel) {
  const p = normalise(rel);
  return p !== null && globToRegExp(pattern).test(p);
}

// Paths a slice may always touch: the status ledger, changelog, decisions, lessons, run records and
// the generated share/ kit. File names count only at the root.
const ALWAYS_FILES = ['HANDOFF.md', 'CHANGELOG.md', 'DECISIONS.md', 'docs/DECISIONS.md', 'docs/LESSONS.md'];
const ALWAYS_GLOBS = ['decisions/**', 'docs/runs/**', 'share/**'];
const always = (p) => ALWAYS_FILES.includes(p) || ALWAYS_GLOBS.some((g) => matches(g, p));

const CATALOG_KIND = /^(skill|agent|hook|template|rule)\//;

/** One token as patterns: [] when it isn't a path, else the brace-expanded globs. */
function tokenPatterns(raw) {
  if (/[<> ]/.test(raw) || CATALOG_KIND.test(raw)) return [];
  const t = raw.replace(/:\d+(-\d+)?$/, '');
  if (!t.includes('/') && !/\.[A-Za-z0-9]+$/.test(t)) return [];
  const glob = t.endsWith('/') ? `${t}**` : t;
  const b = glob.match(/^([^{}]*)\{([^{}]*)\}(.*)$/);
  return b ? b[2].split(',').map((alt) => `${b[1]}${alt}${b[3]}`) : [glob];
}

/** The file patterns of one slice's text: backticked tokens on its `- **Files:**` line and the nested lines below it. */
export function parseFiles(sliceText) {
  const out = [];
  let inFiles = false;
  for (const line of sliceText.split('\n')) {
    if (/^#{1,6}\s/.test(line)) {
      inFiles = false;
      continue;
    }
    const f = line.match(/^\s*- \*\*([^*]+):\*\*(.*)$/);
    if (f) inFiles = f[1].trim() === 'Files';
    if (!inFiles) continue;
    for (const m of (f ? f[2] : line).matchAll(/`([^`]+)`/g)) for (const p of tokenPatterns(m[1])) if (!out.includes(p)) out.push(p);
  }
  return out;
}

/** The text of one slice, from its `###` heading to the next heading of level 3 or above; null if absent. */
function sliceText(text, sliceId) {
  const lines = text.split('\n');
  const named = lines.some((l) => /^###\s+P\d+\.M\d+\.S\d+\b/.test(l));
  const want = named ? sliceId : sliceId.replace(/^P\d+\.M\d+\./, '');
  const start = lines.findIndex((l) => {
    const m = l.match(/^###\s+((?:P\d+\.M\d+\.)?S\d+)\b/);
    return m && m[1] === want;
  });
  if (start < 0) return null;
  const end = lines.findIndex((l, i) => i > start && /^#{1,3}\s/.test(l));
  return lines.slice(start, end < 0 ? lines.length : end).join('\n');
}

export function scope(specPath, sliceId, base, head, { cwd = process.cwd() } = {}) {
  if (!sliceId || !base || !head) return fail('usage: run.mjs scope <spec> <slice-id> <base> <head>');
  let text;
  try {
    text = fs.readFileSync(path.resolve(cwd, specPath), 'utf8');
  } catch {
    return fail(`cannot read spec: ${specPath}`);
  }
  const slice = sliceText(text, sliceId);
  if (slice === null) return fail(`no slice ${sliceId} in ${specPath}`);
  const patterns = parseFiles(slice);
  if (!patterns.length) return ok('scope: no file list');
  let diff;
  try {
    diff = execFileSync('git', ['diff', '--name-only', '--no-renames', `${base}...${head}`], {
      cwd: gitRoot(cwd),
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'pipe'],
    });
  } catch (e) {
    return fail(`git diff failed: ${String(e.stderr || e.message).trim()}`);
  }
  const outside = diff
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean)
    .filter((p) => !always(p) && !patterns.some((g) => matches(g, p)));
  return outside.length ? ok(...outside, `scope: ${outside.length} outside`) : ok('scope: ok');
}

// ---------- check ----------

const COST = /^(est\. \$\d+(\.\d+)?|not measured)$/;

export function check(file) {
  let text;
  try {
    text = fs.readFileSync(file, 'utf8');
  } catch {
    return fail(`cannot read record: ${file}`);
  }
  const errs = [];
  for (const h of ['Slices', 'Stops', 'Log', 'Report', 'Next']) if (!section(text, h)) errs.push(`missing heading: ## ${h}`);
  const st = field(text, 'Status');
  if (st !== 'Running' && st !== 'Ended') errs.push(`Status "${st ?? ''}" is not Running or Ended`);
  const report = table(section(text, 'Report'));
  if (st === 'Ended') {
    if (!field(text, 'Stop')) errs.push('Ended with no Stop');
    if (!report.rows.length) errs.push('Ended with no Report row');
  }
  if (report.rows.length && !report.header.includes('Est. cost')) errs.push('Report has no Est. cost column');
  for (const row of report.rows) {
    const c = row['Est. cost'];
    if (c !== undefined && !COST.test(c)) errs.push(`${row.Slice ?? 'a Report row'}: Est. cost "${c}" is not "est. $<n>" or "not measured"`);
  }
  return errs.length ? fail(...errs) : ok('check: ok');
}

// ---------- CLI ----------

function flags(args) {
  const out = { _: [] };
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a.startsWith('--')) out[a.slice(2)] = args[++i];
    else out._.push(a);
  }
  return out;
}

export function cli(argv, cwd = process.cwd()) {
  const [cmd, ...rest] = argv;
  const f = flags(rest);
  const [target] = f._;
  const usage = fail('usage: run.mjs queue|init <spec> --milestone P<n>.M<n> | status <record> [--now <iso>] | scope <spec> <slice-id> <base> <head> | check <record>');
  if (!target) return usage;
  const abs = path.resolve(cwd, target);
  if (cmd === 'queue') return queue(abs, f.milestone);
  if (cmd === 'init') return init(target, f.milestone, { slices: f.slices, hours: f.hours, now: f.now, cwd });
  if (cmd === 'status') return status(abs, { now: f.now });
  if (cmd === 'scope') return scope(target, f._[1], f._[2], f._[3], { cwd });
  if (cmd === 'check') return check(abs);
  return usage;
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  const r = cli(process.argv.slice(2));
  (r.code ? process.stderr : process.stdout).write(`${r.lines.join('\n')}\n`);
  process.exitCode = r.code;
}
