#!/usr/bin/env node
// Sync shared AI rules, skills, agents, hooks and workflows from AI-Master-Instructions
// into this project, as pinned by .ai-master.json. No dependencies; Node 18 or newer.
//
//   node .claude/master/sync.mjs              sync to the version in .ai-master.json
//   node .claude/master/sync.mjs --check      verify synced files against .ai-master.lock (CI); notes a
//                                             newer master release (AI_MASTER_NO_UPDATE_CHECK=1 skips it)
//   node .claude/master/sync.mjs --dry-run    show what a sync would change
//   node <master>/sync/sync.mjs --init <mode> --source <master>
//                                             start a project in a mode (rapid, prototype or full; D-089):
//                                             writes .ai-master.json and the mode's starter files, then syncs
//   node .claude/master/sync.mjs --mode <mode>
//                                             move the project to another mode (change-mode skill), then sync
//   --version vX.Y.Z                          with --init and no --source: the master tag to clone
//   --source DIR (or AI_MASTER_DIR)           use a local master checkout instead of cloning
//   --target DIR                              project root (default: current directory)
//
// Synced files are owned by the master: change them there, never here (rule SRC-06).

import { createHash } from 'node:crypto';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const MASTER_REPO = 'https://github.com/DdraigFawr13/AI-Master-Instructions';
export const MANIFEST = '.ai-master.json';
export const LOCK = '.ai-master.lock';
export const RULES_OUT = '.claude/master/RULES.md';
export const SCRIPT_OUT = '.claude/master/sync.mjs';
export const SETTINGS = '.claude/settings.json';
export const SCRIPT_PATH = fileURLToPath(import.meta.url);
export const BUDGET_FILES = [RULES_OUT, 'AGENTS.md', 'CLAUDE.md'];
/** Read at session start besides HANDOFF and the DECISIONS headings (spec project-modes, Start budget). */
export const START_FILES = ['CLAUDE.md', '.claude/CLAUDE.md', 'AGENTS.md', RULES_OUT, 'NOTES.md'];
const SYNCED_KINDS = new Set(['skill', 'agent', 'hook', 'workflow']);
const RULE_LINE = /^- \*\*([A-Z]+-\d+)\*\* (.*)$/;
const WHY_LINE = /^\s+<!-- why: (.+?) \| source: (.+?) -->$/;
const PRETTIER_START = '# ai-master:start (managed by .claude/master/sync.mjs)';
const PRETTIER_END = '# ai-master:end';
const GUARDS_DIR = '.claude/hooks/guards/';

export class SyncError extends Error {}

// ---------- rules ----------

/** Parse one rule file into { title, rules: [{ id, text, neverOverride, superseded, why, source }] }. */
export function parseRules(text, file = 'rules') {
  // A Windows checkout can have CRLF line ends; without this every rule line fails to match (issue #94).
  const lines = text.replace(/\r\n?/g, '\n').split('\n');
  const title = (lines.find((l) => l.startsWith('# ')) ?? '').slice(2).trim();
  if (!title) throw new SyncError(`${file}: missing "# Title" line`);
  const rules = [];
  lines.forEach((line, i) => {
    const m = RULE_LINE.exec(line);
    if (!m && line.startsWith('- **')) throw new SyncError(`${file}:${i + 1}: rule line does not parse (expected "- **AB-01** text"): ${line.slice(0, 60)}`);
    if (!m) return;
    const why = WHY_LINE.exec(lines[i + 1] ?? '');
    rules.push({
      id: m[1],
      text: m[2],
      neverOverride: m[2].trim().endsWith('(never override)'),
      superseded: m[2].startsWith('SUPERSEDED'),
      why: why?.[1] ?? null,
      source: why?.[2] ?? null,
    });
  });
  return { title, rules };
}

/**
 * Read the rule files of the given layers in layer order. Within a layer, files listed in `order`
 * (catalog.json "ruleOrder", paths such as core/rules/working-style.md) come first in list order,
 * then the rest by file name.
 */
export function loadRules(sourceDir, layers, order = []) {
  const files = [];
  for (const layer of layers) {
    const dir = path.join(sourceDir, layer, 'rules');
    if (!fs.existsSync(dir)) continue;
    const rank = (name) => {
      const i = order.indexOf(path.posix.join(layer, 'rules', name));
      return i === -1 ? order.length : i;
    };
    const names = fs.readdirSync(dir).filter((n) => n.endsWith('.md')).sort();
    names.sort((a, b) => rank(a) - rank(b));
    for (const name of names) {
      const rel = path.posix.join(layer, 'rules', name);
      files.push({ path: rel, ...parseRules(fs.readFileSync(path.join(dir, name), 'utf8'), rel) });
    }
  }
  return files;
}

const NEVER = ' (never override)';

/**
 * Render RULES.md: headings demoted, why/source comments and superseded rules stripped, overridden rules
 * replaced by a pointer, and " (never override)" dropped from rules a synced hook enforces (D-034).
 */
export function renderRules(ruleFiles, { version, overrides = [], enforced = new Set(), profile, replaced = new Map() }) {
  const overridden = new Set(overrides.map((o) => o.id));
  const out = [
    `# Shared rules (AI-Master-Instructions ${version}${profile && profile !== 'full' ? `, ${profile} profile` : ''})`,
    '',
    'Generated by `.claude/master/sync.mjs`; don\'t edit. A project overrides a rule by id in AGENTS.md "Overrides" and `.ai-master.json`.',
  ];
  for (const file of ruleFiles) {
    out.push('', `## ${file.title}`, '');
    for (const rule of file.rules.filter((r) => !r.superseded)) {
      out.push(
        replaced.has(rule.id)
          ? `- **${rule.id}** Replaced in this setup by ${replaced.get(rule.id)}.`
          : overridden.has(rule.id)
          ? `- **${rule.id}** Overridden by this project: see AGENTS.md "Overrides".`
          : `- **${rule.id}** ${enforced.has(rule.id) && rule.text.trimEnd().endsWith(NEVER) ? rule.text.trimEnd().slice(0, -NEVER.length) : rule.text}`,
      );
    }
  }
  return out.join('\n') + '\n';
}

/**
 * Platform layers (D-105): a layer listed in catalog.json "platforms" replaces some core rules with its own
 * (`replaces`: old id -> new id) and drops items that only work elsewhere (`drops`). They are picked like any
 * layer, in the manifest's `layers`, with any mode; profileRules keeps a platform rule only with the rule it replaces.
 */
export function platformLayers(catalog, layers) {
  return layers.filter((l) => catalog.platforms?.[l]);
}

/** The rule replacements of the selected platform layers, old id -> new id. */
export function platformReplacements(catalog, layers) {
  const out = new Map();
  for (const l of platformLayers(catalog, layers)) for (const [from, to] of Object.entries(catalog.platforms[l].replaces ?? {})) out.set(from, to);
  return out;
}

/** The item ids the selected platform layers drop. */
export function platformDrops(catalog, layers) {
  return new Set(platformLayers(catalog, layers).flatMap((l) => catalog.platforms[l].drops ?? []));
}

/** Problems with catalog.json "platforms": known platform layers, live overridable rules, known items. */
export function platformProblems(catalog, ruleFiles) {
  const out = [];
  const rules = new Map(ruleFiles.flatMap((f) => f.rules.map((r) => [r.id, { ...r, file: f.path }])));
  const ids = new Set(catalog.items.map((i) => i.id));
  const seen = new Map();
  for (const [layer, p] of Object.entries(catalog.platforms ?? {})) {
    if (!catalog.layers.includes(layer)) out.push(`catalog: platform ${layer} is not a layer`);
    if (!layer.startsWith('platforms/')) out.push(`catalog: platform ${layer} must be under platforms/`);
    for (const [from, to] of Object.entries(p.replaces ?? {})) {
      const old = rules.get(from);
      const neu = rules.get(to);
      if (!old || !old.file.startsWith('core/')) out.push(`catalog: platform ${layer} replaces ${from}, which is not a core rule`);
      else if (old.superseded) out.push(`catalog: platform ${layer} replaces superseded rule ${from}`);
      else if (old.neverOverride || catalog.floor?.includes(from)) out.push(`catalog: platform ${layer} replaces ${from}, which can't be overridden`);
      if (!neu || !neu.file.startsWith(`${layer}/`)) out.push(`catalog: platform ${layer} replaces ${from} with ${to}, which is not a rule in ${layer}`);
      else if (neu.superseded) out.push(`catalog: platform ${layer} replaces ${from} with superseded rule ${to}`);
      if (seen.has(from)) out.push(`catalog: ${from} is replaced by both ${seen.get(from)} and ${layer}`);
      seen.set(from, layer);
    }
    for (const id of p.drops ?? []) {
      if (!ids.has(id)) out.push(`catalog: platform ${layer} drops unknown item ${id}`);
    }
  }
  return out;
}

/** Problems with catalog items' `enforces`: each id must exist, be live and be marked "(never override)" (J8). */
export function enforcesProblems(items, ruleFiles) {
  const byId = new Map(ruleFiles.flatMap((f) => f.rules.map((r) => [r.id, r])));
  const out = [];
  for (const item of items) {
    if (item.enforces === undefined) continue;
    if (!Array.isArray(item.enforces) || !item.enforces.length) {
      out.push(`catalog: ${item.id} "enforces" must be a non-empty list of rule ids`);
      continue;
    }
    for (const id of item.enforces) {
      const r = byId.get(id);
      if (!r) out.push(`catalog: ${item.id} enforces unknown rule ${id}`);
      else if (r.superseded) out.push(`catalog: ${item.id} enforces superseded rule ${id}`);
      else if (!r.neverOverride) out.push(`catalog: ${item.id} enforces ${id}, which is not marked "(never override)"`);
    }
  }
  return out;
}

// ---------- catalog, manifest, selection ----------

export function loadCatalog(sourceDir) {
  const file = path.join(sourceDir, 'catalog.json');
  if (!fs.existsSync(file)) throw new SyncError(`no catalog.json in ${sourceDir}`);
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}

export function readManifest(targetDir) {
  const file = path.join(targetDir, MANIFEST);
  if (!fs.existsSync(file)) throw new SyncError(`no ${MANIFEST} in ${targetDir}; see the bootstrap-project skill`);
  const manifest = JSON.parse(fs.readFileSync(file, 'utf8'));
  manifest.layers ??= ['core'];
  manifest.exclude ??= [];
  manifest.overrides ??= [];
  manifest.profile ??= 'full';
  if (!manifest.version) throw new SyncError(`${MANIFEST}: "version" is required (a master tag such as v0.1.0)`);
  return manifest;
}

/** Hash of the manifest's meaning, so whitespace edits don't count as drift. */
export function manifestHash(manifest) {
  const { version, layers, exclude, overrides, profile } = manifest;
  // "full" hashes like a manifest without the field, so existing locks stay valid.
  return sha256(JSON.stringify({ version, layers, exclude, overrides, ...(profile && profile !== 'full' && { profile }) }));
}

/** A manifest's mode name: "full" when unset, and the retired "lite" read as "rapid" (D-089). */
export function modeName(profile) {
  if (!profile) return 'full';
  return profile === 'lite' ? 'rapid' : profile;
}

/**
 * The manifest's profile from catalog.json "profiles", or null for "full" (everything the layers hold).
 * A profile either keeps a list of core rules and items (`rules`, `items`; D-056) or keeps every layer and
 * item and drops some rules (`drop`; D-089).
 */
export function profileOf(catalog, manifest) {
  const name = modeName(manifest.profile);
  if (name === 'full') return null;
  const profile = catalog.profiles?.[name];
  if (!profile) throw new SyncError(`unknown profile "${name}"; known: full, ${Object.keys(catalog.profiles ?? {}).join(', ')}`);
  if (profile.drop) return { name, drop: new Set(profile.drop) };
  const extra = manifest.layers.filter((l) => l !== 'core' && !catalog.platforms?.[l]);
  if (extra.length) throw new SyncError(`profile "${name}" takes the core layer only, not ${extra.join(', ')}; use "full" for stacks and project types`);
  return { name, rules: new Set(profile.rules), items: new Set(profile.items) };
}

/** Rule files cut down to a profile's rules; files left with no rules are dropped. */
export function profileRules(ruleFiles, profile, replaced = new Map()) {
  if (!profile) return ruleFiles;
  const keepCore = profile.drop ? (id) => !profile.drop.has(id) : (id) => profile.rules.has(id);
  // A platform rule follows the core rule it replaces; one that replaces none goes with every mode (D-105).
  const replaces = new Map([...replaced].map(([from, to]) => [to, from]));
  const keep = (f) => (r) => (f.path.startsWith('platforms/') ? !replaces.has(r.id) || keepCore(replaces.get(r.id)) : keepCore(r.id));
  return ruleFiles.map((f) => ({ ...f, rules: f.rules.filter(keep(f)) })).filter((f) => f.rules.length);
}

/** Validate the manifest against the catalog and rules; return the items to sync. */
export function select(catalog, ruleFiles, manifest) {
  const known = new Set(catalog.layers);
  for (const layer of manifest.layers) {
    if (!known.has(layer)) throw new SyncError(`unknown layer "${layer}"; known: ${catalog.layers.join(', ')}`);
  }
  if (!manifest.layers.includes('core')) throw new SyncError('layer "core" is required');

  const itemIds = new Set(catalog.items.map((i) => i.id));
  for (const ex of manifest.exclude) {
    if (!itemIds.has(ex.id)) throw new SyncError(`exclude: unknown item "${ex.id}"`);
    if (!ex.reason) throw new SyncError(`exclude "${ex.id}": a reason is required`);
  }

  const rules = new Map(ruleFiles.flatMap((f) => f.rules).map((r) => [r.id, r]));
  for (const ov of manifest.overrides) {
    const rule = rules.get(ov.id);
    if (!rule) throw new SyncError(`override: unknown rule "${ov.id}" in the selected layers`);
    if (rule.superseded) {
      throw new SyncError(`override: ${ov.id} is superseded (${rule.text.split(':')[0]}); override the rule named there instead`);
    }
    if (rule.neverOverride) throw new SyncError(`override: ${ov.id} is marked "never override"`);
    if (catalog.floor?.includes(ov.id)) throw new SyncError(`override: ${ov.id} is in the safety floor`);
    if (!ov.reason) throw new SyncError(`override "${ov.id}": a reason is required`);
  }

  const excluded = new Set([...manifest.exclude.map((e) => e.id), ...platformDrops(catalog, manifest.layers)]);
  const profile = profileOf(catalog, manifest);
  // Layer order decides precedence: a later layer's item with the same dest wins.
  const byDest = new Map();
  for (const layer of catalog.layers.filter((l) => manifest.layers.includes(l))) {
    for (const item of catalog.items) {
      if (item.layer === layer && SYNCED_KINDS.has(item.kind) && !excluded.has(item.id) && (!profile?.items || profile.items.has(item.id))) byDest.set(item.dest, item);
    }
  }
  return [...byDest.values()];
}

// ---------- file plan ----------

/** Build { relPath: Buffer } for everything sync writes, plus the executable set. */
export function plan(sourceDir, catalog, manifest, scriptSource) {
  const allRules = loadRules(sourceDir, catalog.layers.filter((l) => manifest.layers.includes(l)), catalog.ruleOrder);
  const ruleFiles = profileRules(allRules, profileOf(catalog, manifest), platformReplacements(catalog, manifest.layers));
  const items = select(catalog, ruleFiles, manifest);
  const files = new Map();
  const executable = new Set();
  for (const item of items) {
    const src = path.join(sourceDir, item.path);
    if (!fs.existsSync(src)) throw new SyncError(`catalog item ${item.id}: missing ${item.path}`);
    for (const rel of walk(src)) {
      const dest = rel === '' ? item.dest : path.posix.join(item.dest, rel);
      const abs = rel === '' ? src : path.join(src, rel);
      files.set(dest, fs.readFileSync(abs));
      if (isExecutable(dest)) executable.add(dest);
    }
  }
  const enforced = new Set(items.flatMap((i) => i.enforces ?? []));
  // A hook may enforce a rule the profile leaves out; only rendered rules matter here.
  files.set(RULES_OUT, Buffer.from(renderRules(ruleFiles, { ...manifest, profile: modeName(manifest.profile), enforced, replaced: platformReplacements(catalog, manifest.layers) })));
  files.set(SCRIPT_OUT, fs.readFileSync(scriptSource));
  executable.add(SCRIPT_OUT);
  return { files, executable, items };
}

/** Whether sync makes a synced file executable (mode 755). */
export function isExecutable(rel) {
  return rel === SCRIPT_OUT || rel.endsWith('.sh') || rel.endsWith('.py');
}

/** Relative file paths under a file or directory ('' for a single file). */
function walk(abs) {
  if (fs.statSync(abs).isFile()) return [''];
  const out = [];
  for (const entry of fs.readdirSync(abs, { withFileTypes: true })) {
    const child = path.join(abs, entry.name);
    if (entry.isDirectory()) out.push(...walk(child).map((r) => path.posix.join(entry.name, r)));
    else out.push(entry.name);
  }
  return out.sort();
}

// ---------- budget ----------

export function measure(targetDir, files = BUDGET_FILES) {
  let lines = 0;
  let bytes = 0;
  for (const rel of files) {
    const abs = path.join(targetDir, rel);
    if (!fs.existsSync(abs)) continue;
    const buf = fs.readFileSync(abs);
    bytes += buf.length;
    lines += buf.toString('utf8').split('\n').length - (buf.at(-1) === 0x0a ? 1 : 0);
  }
  return { lines, bytes };
}

export function budgetProblems(size, budget) {
  const problems = [];
  if (size.lines > budget.lines) problems.push(`${size.lines} lines > ${budget.lines}`);
  if (size.bytes > budget.bytes) problems.push(`${size.bytes} bytes > ${budget.bytes}`);
  return problems;
}

/**
 * Bytes a session reads at start (CTX-01): START_FILES, the HANDOFF findHandoff picks, and the `## D-` heading
 * lines of docs/DECISIONS.md (else decisions/DECISIONS.md), each counted with one newline. Missing files are left out.
 */
export function measureStart(targetDir) {
  const files = [];
  for (const rel of [...START_FILES, findHandoff(targetDir)].filter(Boolean)) {
    const abs = path.join(targetDir, rel);
    if (fs.existsSync(abs)) files.push({ rel, bytes: fs.statSync(abs).size });
  }
  const decisions = ['docs/DECISIONS.md', 'decisions/DECISIONS.md'].find((p) => fs.existsSync(path.join(targetDir, p)));
  if (decisions) {
    const heads = fs.readFileSync(path.join(targetDir, decisions), 'utf8').split('\n').filter((l) => /^## D-/.test(l));
    files.push({ rel: `${decisions} headings`, bytes: heads.reduce((n, l) => n + Buffer.byteLength(l) + 1, 0) });
  }
  return { total: files.reduce((n, f) => n + f.bytes, 0), files };
}

/** A note when the start reading is over its cap; it never fails, since HANDOFF and DECISIONS grow every session (D-091 E6). */
export function startBudgetNotes(targetDir, budget) {
  if (!budget) return [];
  const { total, files } = measureStart(targetDir);
  if (total <= budget.bytes) return [];
  return [`start budget: ${total} B > ${budget.bytes} B (${files.map((f) => `${f.rel} ${f.bytes} B`).join(', ')}); trim HANDOFF (CTX-02) or AGENTS.md`];
}

/**
 * Problems with how Claude Code loads the rules: it reads CLAUDE.md (or .claude/CLAUDE.md), not AGENTS.md, so
 * without an import of RULES.md and AGENTS.md a session starts with neither (Project-Vulcan, D-071).
 */
export function loaderProblems(targetDir) {
  const rel = ['CLAUDE.md', '.claude/CLAUDE.md'].find((p) => fs.existsSync(path.join(targetDir, p)));
  if (!rel) return [`no CLAUDE.md, so Claude Code loads neither AGENTS.md nor ${RULES_OUT}; add one importing @AGENTS.md and @${RULES_OUT}`];
  const lines = fs.readFileSync(path.join(targetDir, rel), 'utf8').split('\n').map((l) => l.trim());
  return ['AGENTS.md', RULES_OUT].filter((f) => !lines.includes(`@${f}`)).map((f) => `${rel} does not import @${f}, so sessions start without it`);
}

/**
 * A note when docs/CLAUDE-PROJECT.md, the text pasted into a Claude Code project's instructions, is over the
 * product's 16,000-character cap (code.claude.com/docs/en/claude-projects), counting only the part below its line.
 */
export function projectNotes(targetDir) {
  const file = path.join(targetDir, 'docs', 'CLAUDE-PROJECT.md');
  if (!fs.existsSync(file)) return [];
  const text = fs.readFileSync(file, 'utf8');
  // Skip YAML front matter, then cut at the first `---` line; with none, count the whole file.
  const body = text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, '');
  const cut = body.search(/^---\s*$/m);
  const pasted = cut < 0 ? body : body.slice(cut).replace(/^---\s*\n/, '');
  const n = [...pasted.trim()].length;
  return n > 16000 ? [`docs/CLAUDE-PROJECT.md pastes ${n} characters, over the project instructions' 16,000 (D-104); move detail into AGENTS.md`] : [];
}

/**
 * A note when a project keeps no lessons file (SRC-05): docs/LESSONS.md or LESSONS.md, or NOTES.md with a
 * "## Lessons" section in Rapid mode. A note, not a failure, since it is the project's own file (D-055).
 */
export function lessonsNotes(targetDir) {
  if (['docs/LESSONS.md', 'LESSONS.md'].some((p) => fs.existsSync(path.join(targetDir, p)))) return [];
  const notes = path.join(targetDir, 'NOTES.md');
  if (fs.existsSync(notes) && /^## Lessons\s*$/m.test(fs.readFileSync(notes, 'utf8'))) return [];
  return ['no lessons file (docs/LESSONS.md, or NOTES.md "## Lessons" in Rapid), so mistakes have nowhere to be counted (SRC-05); copy the master\'s LESSONS template'];
}

/** The HANDOFF file a project keeps, as CTX-02 places it: docs/HANDOFF.md or HANDOFF.md; null when none. */
export function findHandoff(targetDir) {
  return ['docs/HANDOFF.md', 'HANDOFF.md'].find((p) => fs.existsSync(path.join(targetDir, p))) ?? null;
}

/**
 * HANDOFF over its size cap (D-055): lines, bytes, and the longest line, since a 60-line limit
 * alone was met with 6.5 KB lines. Returns problem strings; empty when within the cap or no file.
 */
export function handoffProblems(targetDir, budget) {
  const rel = findHandoff(targetDir);
  if (!rel || !budget) return [];
  const text = fs.readFileSync(path.join(targetDir, rel), 'utf8');
  const rows = text.split('\n');
  const lines = rows.length - (text.endsWith('\n') ? 1 : 0);
  const bytes = Buffer.byteLength(text);
  const longest = rows.reduce((m, r, i) => (r.length > m.len ? { len: r.length, at: i + 1 } : m), { len: 0, at: 0 });
  const out = [];
  if (lines > budget.lines) out.push(`${rel} has ${lines} lines > ${budget.lines}`);
  if (bytes > budget.bytes) out.push(`${rel} is ${bytes} bytes > ${budget.bytes}`);
  if (longest.len > budget.lineChars) out.push(`${rel}:${longest.at} is ${longest.len} characters > ${budget.lineChars}`);
  return out;
}

// ---------- hook settings ----------

/** Read the project's .claude/settings.json; null when missing. Invalid JSON or a bad "hooks" shape is a SyncError. */
export function readSettings(targetDir) {
  const file = path.join(targetDir, SETTINGS);
  if (!fs.existsSync(file)) return null;
  let data;
  try {
    data = JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch (err) {
    throw new SyncError(`${SETTINGS} is not valid JSON (${err.message}); fix it, then sync again`);
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new SyncError(`${SETTINGS} must hold a JSON object`);
  const hooks = data.hooks;
  const ok = hooks === undefined || (hooks && typeof hooks === 'object' && !Array.isArray(hooks) && Object.values(hooks).every(Array.isArray));
  if (!ok) throw new SyncError(`${SETTINGS}: "hooks" must be an object of arrays`);
  return data;
}

/** The hook groups the selected items register, one per command: [{ event, matcher, command, timeout }]. */
export function ownedGroups(items) {
  const out = [];
  for (const item of items) {
    for (const [event, groups] of Object.entries(item.settings ?? {})) {
      for (const group of groups) {
        for (const hook of group.hooks) out.push({ event, matcher: group.matcher ?? null, command: hook.command, timeout: hook.timeout ?? null });
      }
    }
  }
  return out;
}

/**
 * Merge sync's hook groups into a project's "hooks" object. Hooks sync added before (the old lock's
 * list) are dropped, then the wanted groups are added unless the project already has a hook with the
 * same command under that event (the project's own; left alone and not recorded).
 */
export function mergeHooks(hooks = {}, previous = [], wanted = []) {
  const key = (event, command) => `${event}\0${command}`;
  const drop = new Set(previous.map((o) => key(o.event, o.command)));
  const wantedByKey = new Map(wanted.map((w) => [key(w.event, w.command), w]));
  const groupOf = (w) => ({
    ...(w.matcher != null && { matcher: w.matcher }),
    hooks: [{ type: 'command', command: w.command, ...(w.timeout != null && { timeout: w.timeout }) }],
  });
  const next = {};
  const placed = new Set();
  for (const [event, groups] of Object.entries(hooks)) {
    const kept = [];
    let removed = false;
    for (const group of groups) {
      const list = Array.isArray(group?.hooks) ? group.hooks : [];
      const left = list.filter((h) => !drop.has(key(event, h?.command)));
      if (left.length === list.length) {
        kept.push(group);
        continue;
      }
      removed = true;
      // A group sync owned that is still wanted is rewritten in place, so the order stays stable.
      const ownedHere = list.filter((h) => drop.has(key(event, h?.command)));
      for (const h of ownedHere) {
        const w = wantedByKey.get(key(event, h.command));
        if (w && !placed.has(key(event, h.command))) {
          kept.push(groupOf(w));
          placed.add(key(event, h.command));
        }
      }
      if (left.length) kept.push({ ...group, hooks: left });
    }
    // Keep an event the project left empty; delete one only when sync emptied it.
    if (kept.length || !removed) next[event] = kept;
  }
  const owned = [];
  for (const w of wanted) {
    const k = key(w.event, w.command);
    if (placed.has(k)) {
      owned.push(w);
      continue;
    }
    const groups = next[w.event] ?? [];
    if (groups.some((g) => (g?.hooks ?? []).some((h) => h?.command === w.command))) continue;
    groups.push(groupOf(w));
    next[w.event] = groups;
    owned.push(w);
  }
  return { hooks: next, owned };
}

/** Problems with the hook entries a lock says sync owns. */
function settingsProblems(targetDir, lock) {
  if (!lock.settings) {
    return Object.keys(lock.files).some((f) => f.startsWith(GUARDS_DIR)) ? ['hook entries missing; run sync again'] : [];
  }
  if (!lock.settings.length) return [];
  let settings;
  try {
    settings = readSettings(targetDir);
  } catch (err) {
    return [err.message];
  }
  const problems = [];
  for (const o of lock.settings) {
    const group = (settings?.hooks?.[o.event] ?? []).find((g) => (g?.hooks ?? []).some((h) => h?.command === o.command));
    const hook = group?.hooks.find((h) => h?.command === o.command);
    if (!hook) problems.push(`${SETTINGS}: ${o.event} hook missing: ${o.command}; run sync again`);
    else if ((group.matcher ?? null) !== o.matcher || (hook.timeout ?? null) !== o.timeout) {
      problems.push(`${SETTINGS}: ${o.event} hook changed (matcher or timeout): ${o.command}; run sync again`);
    }
  }
  return problems;
}

// ---------- sync and check ----------

/** Never silently replace a project's own file: it must be removed or the item excluded first. */
function refuseClashes(targetDir, files, oldLock) {
  const owned = new Set(Object.keys(oldLock?.files ?? {}));
  const clashes = [...files].filter(([rel, buf]) => {
    const abs = path.join(targetDir, rel);
    return !owned.has(rel) && fs.existsSync(abs) && !fs.readFileSync(abs).equals(buf);
  });
  if (clashes.length) {
    throw new SyncError(`would overwrite project files: ${clashes.map(([rel]) => rel).join(', ')}. Delete them (if the master version replaces them) or exclude the item in ${MANIFEST}.`);
  }
}

export function sync({ targetDir, sourceDir, dryRun = false, log = console.log }) {
  const manifest = readManifest(targetDir);
  const catalog = loadCatalog(sourceDir);
  const scriptSource = path.join(sourceDir, 'sync', 'sync.mjs');
  const { files, executable, items } = plan(sourceDir, catalog, manifest, scriptSource);
  const oldLock = readLock(targetDir);

  // Parse the project's settings before writing anything, so invalid JSON stops the sync cleanly.
  const settings = readSettings(targetDir);
  const oldHooks = settings?.hooks ?? {};
  const merged = mergeHooks(oldHooks, oldLock?.settings ?? [], ownedGroups(items));
  const settingsChanged = JSON.stringify(merged.hooks) !== JSON.stringify(oldHooks);

  refuseClashes(targetDir, files, oldLock);

  const changes = [];
  for (const [rel, buf] of files) {
    const abs = path.join(targetDir, rel);
    const same = fs.existsSync(abs) && fs.readFileSync(abs).equals(buf);
    if (!same) changes.push(`${fs.existsSync(abs) ? 'update' : 'add'} ${rel}`);
    if (!dryRun && !same) {
      fs.mkdirSync(path.dirname(abs), { recursive: true });
      fs.writeFileSync(abs, buf);
    }
    if (!dryRun && executable.has(rel)) fs.chmodSync(abs, 0o755);
  }
  for (const rel of Object.keys(oldLock?.files ?? {})) {
    if (files.has(rel) || !fs.existsSync(path.join(targetDir, rel))) continue;
    changes.push(`remove ${rel}`);
    if (!dryRun) removeAndPrune(targetDir, rel);
  }
  if (settingsChanged) {
    changes.push(`${settings ? 'update' : 'add'} ${SETTINGS}`);
    if (!dryRun) {
      const next = { ...(settings ?? {}), hooks: merged.hooks };
      if (!Object.keys(merged.hooks).length) delete next.hooks;
      fs.mkdirSync(path.join(targetDir, path.dirname(SETTINGS)), { recursive: true });
      fs.writeFileSync(path.join(targetDir, SETTINGS), JSON.stringify(next, null, 2) + '\n');
    }
  }

  const lock = {
    version: manifest.version,
    commit: gitCommit(sourceDir),
    manifest: manifestHash(manifest),
    budget: catalog.budget.consumer,
    ...(catalog.budget.start && { budgetStart: catalog.budget.start }),
    ...(catalog.budget.handoff && { handoff: catalog.budget.handoff }),
    files: Object.fromEntries([...files].sort(([a], [b]) => a.localeCompare(b)).map(([rel, buf]) => [rel, sha256(buf)])),
    settings: merged.owned,
  };
  if (!dryRun) {
    fs.writeFileSync(path.join(targetDir, LOCK), JSON.stringify(lock, null, 2) + '\n');
    updatePrettierIgnore(targetDir, [...files.keys()], log);
  }

  for (const c of changes) log(`${dryRun ? '[dry-run] ' : ''}${c}`);
  log(`${changes.length} change(s); AI-Master-Instructions ${manifest.version} (${lock.commit.slice(0, 12)})`);

  if (manifest.profile === 'lite') log(`note: profile "lite" is now "rapid"; change it in ${MANIFEST}`);
  const guards = manifest.exclude.find((e) => e.id === 'hook/guards');
  if (guards) log(`note: safety guards excluded (${guards.reason})`);

  for (const n of handoffProblems(targetDir, lock.handoff)) log(`note: ${n} (CTX-02); move finished entries to docs/archive/`);
  const problems = budgetProblems(measure(targetDir), lock.budget);
  if (problems.length) {
    throw new SyncError(`start-up size over budget (${BUDGET_FILES.join(' + ')}): ${problems.join(', ')}. Shorten AGENTS.md or exclude layers.`);
  }
  return { changes, lock };
}

/**
 * Verify synced files, manifest and size budget against the lock. Needs no access to the master.
 * Returns { problems, notes }: problems fail --check, notes are printed only.
 */
export function check({ targetDir }) {
  const lock = readLock(targetDir);
  if (!lock) throw new SyncError(`no ${LOCK}; run node ${SCRIPT_OUT}`);
  const problems = [];
  const manifest = readManifest(targetDir);
  if (manifestHash(manifest) !== lock.manifest) problems.push(`${MANIFEST} changed since the last sync; run node ${SCRIPT_OUT}`);
  for (const [rel, hash] of Object.entries(lock.files)) {
    const abs = path.join(targetDir, rel);
    if (!fs.existsSync(abs)) problems.push(`missing ${rel}`);
    else if (sha256(fs.readFileSync(abs)) !== hash) problems.push(`modified ${rel} (synced files are edited in the master, rule SRC-06)`);
  }
  problems.push(...modeProblems(targetDir, Object.keys(lock.files).filter((rel) => isExecutable(rel) && fs.existsSync(path.join(targetDir, rel)))));
  problems.push(...settingsProblems(targetDir, lock));
  problems.push(...loaderProblems(targetDir));
  const over = budgetProblems(measure(targetDir), lock.budget);
  if (over.length) problems.push(`start-up size over budget: ${over.join(', ')}`);
  const notes = [];
  const guards = manifest.exclude.find((e) => e.id === 'hook/guards');
  if (guards) notes.push(`safety guards excluded (${guards.reason})`);
  // A HANDOFF over its cap is a note, not a failure: it is the project's file, not a synced one (D-055).
  notes.push(...handoffProblems(targetDir, lock.handoff).map((n) => `${n} (CTX-02); move finished entries to docs/archive/`));
  notes.push(...startBudgetNotes(targetDir, lock.budgetStart));
  notes.push(...lessonsNotes(targetDir));
  notes.push(...projectNotes(targetDir));
  return { problems, notes };
}

/**
 * Synced scripts that lost their exec bit (issue #94: a Windows clone committed them as 100644, and the
 * SessionStart hook then failed with exit 126). Git's index decides for tracked files, since that is what
 * a fresh clone gets; untracked ones are checked on disk, except on Windows, which has no exec bit.
 */
export function modeProblems(targetDir, rels) {
  if (!rels.length) return [];
  const tracked = new Map();
  try {
    const out = execFileSync('git', ['-C', targetDir, 'ls-files', '-s', '-z', '--', ...rels], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });
    for (const entry of out.split('\0').filter(Boolean)) {
      const tab = entry.indexOf('\t');
      tracked.set(entry.slice(tab + 1), entry.slice(0, 6));
    }
  } catch {
    // not a git repo: check the files on disk only
  }
  const problems = [];
  for (const rel of rels) {
    const mode = tracked.get(rel);
    if (mode !== undefined) {
      if (mode !== '100755') problems.push(`not executable in git (mode ${mode}): ${rel}; run git update-index --chmod=+x -- ${rel} and commit`);
    } else if (process.platform !== 'win32' && (fs.statSync(path.join(targetDir, rel)).mode & 0o111) === 0) {
      problems.push(`not executable: ${rel}; run node ${SCRIPT_OUT} or chmod +x ${rel}`);
    }
  }
  return problems;
}

// ---------- helpers ----------

export function sha256(data) {
  return createHash('sha256').update(data).digest('hex');
}

function readLock(targetDir) {
  const file = path.join(targetDir, LOCK);
  return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : null;
}

function gitCommit(dir) {
  try {
    return execFileSync('git', ['-C', dir, 'rev-parse', 'HEAD'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return 'unknown';
  }
}

function removeAndPrune(targetDir, rel) {
  fs.rmSync(path.join(targetDir, rel), { force: true });
  let dir = path.dirname(path.join(targetDir, rel));
  const root = path.resolve(targetDir);
  while (dir !== root && fs.existsSync(dir) && fs.readdirSync(dir).length === 0) {
    fs.rmdirSync(dir);
    dir = path.dirname(dir);
  }
}

/** Keep Prettier off synced files, which it would otherwise reformat (rule SRC-06). */
function updatePrettierIgnore(targetDir, synced, log) {
  const ignoreFile = path.join(targetDir, '.prettierignore');
  const pkgFile = path.join(targetDir, 'package.json');
  const usesPrettier =
    fs.existsSync(ignoreFile) ||
    fs.readdirSync(targetDir).some((n) => n.startsWith('.prettierrc') || n.startsWith('prettier.config')) ||
    (fs.existsSync(pkgFile) && /"prettier"/.test(fs.readFileSync(pkgFile, 'utf8')));
  if (!usesPrettier) return;

  // The guard hook writes one-line JSON drift files that Prettier would reject (issue #94).
  const entries = new Set([LOCK, '.claude/master/', 'docs/harness/drift/']);
  for (const rel of synced) {
    const skill = /^(\.claude\/skills\/[^/]+\/)/.exec(rel);
    entries.add(skill ? skill[1] : rel);
  }
  const block = [PRETTIER_START, ...[...entries].sort(), PRETTIER_END].join('\n');
  const old = fs.existsSync(ignoreFile) ? fs.readFileSync(ignoreFile, 'utf8') : '';
  const start = old.indexOf(PRETTIER_START);
  const end = old.indexOf(PRETTIER_END);
  const next =
    start >= 0 && end > start
      ? old.slice(0, start) + block + old.slice(end + PRETTIER_END.length)
      : (old && !old.endsWith('\n') ? old + '\n' : old) + (old ? '\n' : '') + block + '\n';
  if (next !== old) {
    fs.writeFileSync(ignoreFile, next);
    log('update .prettierignore (ai-master block)');
  }
}

function resolveSource(argSource, version) {
  const dir = argSource ?? process.env.AI_MASTER_DIR;
  if (dir) return { dir: path.resolve(dir), cleanup: () => {} };
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ai-master-'));
  execFileSync('git', ['clone', '--quiet', '--depth', '1', '--branch', version, MASTER_REPO, tmp], { stdio: 'inherit' });
  return { dir: tmp, cleanup: () => fs.rmSync(tmp, { recursive: true, force: true }) };
}

/** The newest version heading in a master checkout's CHANGELOG.md, such as v4.6.0. */
export function latestVersion(sourceDir) {
  const file = path.join(sourceDir, 'CHANGELOG.md');
  const m = fs.existsSync(file) && /^## (v\d+\.\d+\.\d+)/m.exec(fs.readFileSync(file, 'utf8'));
  if (!m) throw new SyncError(`no "## vX.Y.Z" heading in ${file}`);
  return m[1];
}

/** Compare two vX.Y.Z versions: negative if a is older, 0 if equal, positive if newer. */
export function compareVersions(a, b) {
  const pa = a.replace(/^v/, '').split('.').map(Number);
  const pb = b.replace(/^v/, '').split('.').map(Number);
  for (let i = 0; i < 3; i++) if (pa[i] !== pb[i]) return pa[i] - pb[i];
  return 0;
}

/** The newest vX.Y.Z tag in `tags` that is newer than `current`, or null. Other tag names are ignored. */
export function newerVersion(current, tags) {
  const newest = tags.filter((t) => /^v\d+\.\d+\.\d+$/.test(t)).sort(compareVersions).at(-1);
  return newest && compareVersions(newest, current) > 0 ? newest : null;
}

/** The master's release tags from GitHub, or null when they can't be read within 10 s (offline, proxy). */
function remoteTags() {
  try {
    const out = execFileSync('git', ['ls-remote', '--tags', '--refs', MASTER_REPO], { encoding: 'utf8', timeout: 10_000, stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, GIT_TERMINAL_PROMPT: '0' } });
    return out.split('\n').map((l) => l.split('refs/tags/')[1]).filter(Boolean);
  } catch {
    return null;
  }
}

/**
 * Start a project in a mode (D-056, D-089): write .ai-master.json, the mode's starter files the project
 * lacks and its overrides, then sync. Never overwrites an existing manifest or starter file; a mode's
 * override is appended to AGENTS.md "Overrides", so the session reads its replacement text.
 */
export function init({ targetDir, sourceDir, profile, version, log = console.log }) {
  const catalog = loadCatalog(sourceDir);
  const name = modeName(profile);
  const modes = ['full', ...Object.keys(catalog.profiles ?? {})];
  if (!modes.includes(name)) throw new SyncError(`unknown mode "${profile}"; known: ${modes.join(', ')}`);
  const manifestFile = path.join(targetDir, MANIFEST);
  if (fs.existsSync(manifestFile)) throw new SyncError(`${MANIFEST} already exists; change its "profile" and run sync instead`);
  const mode = catalog.profiles?.[name] ?? {};
  const overrides = (mode.overrides ?? []).map(({ id, reason }) => ({ id, reason }));
  const manifest = { version: version ?? latestVersion(sourceDir), profile: name, layers: ['core'], exclude: [], overrides };
  fs.writeFileSync(manifestFile, JSON.stringify(manifest, null, 2) + '\n');
  log(`add ${MANIFEST} (${manifest.version}, ${name} mode)`);
  for (const id of mode.templates ?? []) {
    const item = catalog.items.find((i) => i.id === id);
    if (!item) throw new SyncError(`profile ${name}: unknown template ${id}`);
    const abs = path.join(targetDir, item.dest);
    if (fs.existsSync(abs)) {
      log(`keep ${item.dest} (exists)`);
      continue;
    }
    fs.mkdirSync(path.dirname(abs), { recursive: true });
    fs.copyFileSync(path.join(sourceDir, item.path), abs);
    log(`add ${item.dest}`);
  }
  for (const ov of mode.overrides ?? []) {
    addOverrideLine(path.join(targetDir, 'AGENTS.md'), `- **${ov.id}** ${ov.text}`);
    log(`add ${ov.id} override to AGENTS.md (${ov.reason})`);
  }
  return sync({ targetDir, sourceDir, log });
}

/**
 * Append a line to the "## Overrides" section of an AGENTS.md, creating the file or the heading when missing.
 * The template's "- <None.>" placeholder is replaced; a CRLF file keeps its line ends.
 */
export function addOverrideLine(file, line) {
  const raw = fs.existsSync(file) ? fs.readFileSync(file, 'utf8') : '';
  const eol = raw.includes('\r\n') ? '\r\n' : '\n';
  const text = raw.replace(/\r\n?/g, '\n');
  const lines = text.replace(/\n+$/, '').split('\n');
  const head = lines.findIndex((l) => /^## Overrides\s*$/.test(l));
  if (head === -1) {
    const out = (text.trim() ? text.replace(/\n*$/, '\n\n') : '') + `## Overrides\n\n${line}\n`;
    fs.writeFileSync(file, out.replace(/\n/g, eol));
    return;
  }
  let end = lines.findIndex((l, i) => i > head && l.startsWith('## '));
  if (end === -1) end = lines.length;
  const none = lines.findIndex((l, i) => i > head && i < end && l.trim() === '- <None.>');
  if (none !== -1) lines[none] = line;
  else {
    let at = end;
    while (at > head + 1 && lines[at - 1].trim() === '') at--;
    lines.splice(at, 0, ...(at === head + 1 ? ['', line] : [line]));
  }
  fs.writeFileSync(file, lines.join(eol) + eol);
}

/** Remove every "- **<id>** ..." line from the "## Overrides" section of an AGENTS.md; a CRLF file keeps its line ends. */
export function removeOverrideLine(file, id) {
  if (!fs.existsSync(file)) return false;
  const raw = fs.readFileSync(file, 'utf8');
  const eol = raw.includes('\r\n') ? '\r\n' : '\n';
  const lines = raw.replace(/\r\n?/g, '\n').split('\n');
  const head = lines.findIndex((l) => /^## Overrides\s*$/.test(l));
  if (head === -1) return false;
  let end = lines.findIndex((l, i) => i > head && l.startsWith('## '));
  if (end === -1) end = lines.length;
  const keep = lines.filter((l, i) => i <= head || i >= end || !l.startsWith(`- **${id}** `));
  if (keep.length === lines.length) return false;
  fs.writeFileSync(file, keep.join(eol));
  return true;
}

// Starter files a move up to Full writes when missing: bootstrap step 4's set (Full has no catalog profile, D-091 E3).
const FULL_TEMPLATES = ['template/agents-md', 'template/claude-md', 'template/handoff', 'template/decisions', 'template/lessons', 'template/settings', 'template/pr-template', 'template/data-sources'];
const MOVE_UP = /\n*<!-- move-up -->[\s\S]*?<!-- \/move-up -->\n?/;

/** Copy a catalog template to its dest when the project lacks it; never overwrites (as `init`). */
function addTemplate(catalog, sourceDir, targetDir, id, log) {
  const item = catalog.items.find((i) => i.id === id);
  if (!item) throw new SyncError(`unknown template ${id}`);
  const abs = path.join(targetDir, item.dest);
  if (fs.existsSync(abs)) return;
  fs.mkdirSync(path.dirname(abs), { recursive: true });
  fs.copyFileSync(path.join(sourceDir, item.path), abs);
  log(`add ${item.dest}`);
}

/** The "- " lines of NOTES.md "## Lessons", without the template's "- <...>" placeholder. */
function notesLessons(file) {
  if (!fs.existsSync(file)) return [];
  const lines = fs.readFileSync(file, 'utf8').replace(/\r\n?/g, '\n').split('\n');
  const head = lines.findIndex((l) => /^## Lessons\s*$/.test(l));
  if (head === -1) return [];
  let end = lines.findIndex((l, i) => i > head && l.startsWith('## '));
  if (end === -1) end = lines.length;
  return lines.slice(head + 1, end).filter((l) => l.startsWith('- ') && !l.startsWith('- <'));
}

/**
 * Move a project to another mode (`--mode`, change-mode skill; project-modes spec "change-mode"). Edits .ai-master.json
 * and the project's files; the sync that follows applies the new manifest. Every move swaps the `mode:` WS-02 override
 * and drops overrides of rules the new mode lacks; existing files are kept and test files and checks are never touched.
 */
export function changeMode({ targetDir, sourceDir, mode, log = console.log }) {
  const catalog = loadCatalog(sourceDir);
  const to = modeName(mode);
  const modes = ['full', ...Object.keys(catalog.profiles ?? {})];
  if (!modes.includes(to)) throw new SyncError(`unknown mode "${mode}"; known: ${modes.join(', ')}`);
  const manifest = readManifest(targetDir);
  const from = modeName(manifest.profile);
  const manifestFile = path.join(targetDir, MANIFEST);
  if (from === to) {
    // The retired "lite" is already Rapid: write the canonical name instead of refusing (audit F6).
    if (manifest.profile && manifest.profile !== to) {
      log(`rename profile "${manifest.profile}" to "${to}" in ${MANIFEST}`);
      fs.writeFileSync(manifestFile, JSON.stringify({ ...manifest, profile: to }, null, 2) + '\n');
      return;
    }
    throw new SyncError(`already in ${to} mode`);
  }
  const next = catalog.profiles?.[to] ?? {};
  const agents = path.join(targetDir, 'AGENTS.md');
  log(`mode: ${from} → ${to}`);

  // Work out the new manifest in memory first.
  const updated = { ...manifest, profile: to };
  // A keep-list mode (Rapid) takes the core layer only.
  const droppedLayers = next.rules ? manifest.layers.filter((l) => l !== 'core') : [];
  if (next.rules) updated.layers = ['core'];
  // The old mode's override goes, and so does any override of a rule the new mode lacks (select() would refuse it).
  const rules = profileRules(loadRules(sourceDir, catalog.layers.filter((l) => updated.layers.includes(l)), catalog.ruleOrder), profileOf(catalog, updated));
  const live = new Set(rules.flatMap((f) => f.rules.filter((r) => !r.superseded).map((r) => r.id)));
  const removed = manifest.overrides.filter((ov) => String(ov.reason ?? '').startsWith('mode:') || !live.has(ov.id));
  updated.overrides = manifest.overrides.filter((ov) => !removed.includes(ov));
  // A project's own override of the mode's rule wins; never add a second, contradicting one (audit F5).
  const kept = (next.overrides ?? []).filter((ov) => updated.overrides.some((o) => o.id === ov.id));
  const added = (next.overrides ?? []).filter((ov) => !kept.includes(ov));
  updated.overrides.push(...added.map((ov) => ({ id: ov.id, reason: ov.reason })));

  // Refuse before touching any file when the sync that follows would refuse the new manifest (audit F7).
  const { files } = plan(sourceDir, catalog, updated, path.join(sourceDir, 'sync', 'sync.mjs'));
  refuseClashes(targetDir, files, readLock(targetDir));

  for (const layer of droppedLayers) log(`dropped layer ${layer}`);
  for (const ov of removed) {
    removeOverrideLine(agents, ov.id);
    if (!String(ov.reason ?? '').startsWith('mode:')) log(`dropped override ${ov.id} (${to} mode has no ${ov.id})`);
  }

  if (to === 'rapid') addTemplate(catalog, sourceDir, targetDir, 'template/rapid-notes', log);
  if (from === 'rapid') {
    for (const id of to === 'full' ? FULL_TEMPLATES : next.templates ?? []) addTemplate(catalog, sourceDir, targetDir, id, log);
    if (fs.existsSync(agents)) {
      const text = fs.readFileSync(agents, 'utf8');
      if (MOVE_UP.test(text)) {
        fs.writeFileSync(agents, text.replace(MOVE_UP, '\n'));
        log('remove the move-up block from AGENTS.md');
      }
    }
    const lessonsFile = path.join(targetDir, 'docs', 'LESSONS.md');
    const have = fs.existsSync(lessonsFile) ? fs.readFileSync(lessonsFile, 'utf8') : '';
    const add = notesLessons(path.join(targetDir, 'NOTES.md')).filter((l) => !have.includes(l));
    if (add.length) {
      addTemplate(catalog, sourceDir, targetDir, 'template/lessons', log);
      const old = fs.readFileSync(lessonsFile, 'utf8');
      fs.writeFileSync(lessonsFile, old.replace(/\n*$/, '\n') + add.join('\n') + '\n');
      log(`copy ${add.length} lesson${add.length === 1 ? '' : 's'} from NOTES.md to docs/LESSONS.md`);
    }
  }

  for (const ov of kept) log(`kept the project's own ${ov.id} override; the ${to} mode's ${ov.id} override is not added`);
  for (const ov of added) {
    addOverrideLine(agents, `- **${ov.id}** ${ov.text}`);
    log(`add ${ov.id} override to AGENTS.md (${ov.reason})`);
  }
  fs.writeFileSync(manifestFile, JSON.stringify(updated, null, 2) + '\n');
  log(`update ${MANIFEST} (profile ${to})`);
}

function parseArgs(argv) {
  const args = { check: false, dryRun: false, source: null, target: process.cwd(), init: null, mode: null, version: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--check') args.check = true;
    else if (a === '--dry-run') args.dryRun = true;
    else if (a === '--source') args.source = argv[++i];
    else if (a === '--target') args.target = path.resolve(argv[++i]);
    else if (a === '--init') {
      args.init = argv[i + 1]?.startsWith('--') ? undefined : argv[++i];
      if (!args.init) throw new SyncError('--init needs a mode: rapid, prototype or full');
    }
    else if (a === '--mode') {
      args.mode = argv[i + 1]?.startsWith('--') ? undefined : argv[++i];
      if (!args.mode) throw new SyncError('--mode needs a mode: rapid, prototype or full');
    }
    else if (a === '--version') args.version = argv[++i];
    else throw new SyncError(`unknown argument ${a}`);
  }
  if (args.mode && (args.init || args.check || args.dryRun)) throw new SyncError('--mode runs alone (with --source or --target), not with --init, --check or --dry-run');
  return args;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.check) {
    const { problems, notes } = check({ targetDir: args.target });
    for (const p of problems) console.error(`ai-master check: ${p}`);
    for (const n of notes) console.log(`ai-master check: note: ${n}`);
    if (problems.length) process.exit(1);
    const lock = readLock(args.target);
    // A newer master release is a note, never a failure: projects upgrade deliberately (README "Update").
    // AI_MASTER_NO_UPDATE_CHECK=1 skips the network call.
    if (lock?.version && !process.env.AI_MASTER_NO_UPDATE_CHECK) {
      const tags = remoteTags();
      const newer = tags && newerVersion(lock.version, tags);
      if (!tags) console.log('ai-master check: note: could not read the master\'s release tags, so a newer version was not checked');
      else if (newer) console.log(`ai-master check: note: ${newer} is out; this project pins ${lock.version}. Bump "version" in ${MANIFEST}, run node ${SCRIPT_OUT}, and read the master's CHANGELOG.md`);
    }
    console.log('ai-master check: OK');
    return;
  }
  if (args.init) {
    if (!args.source && !process.env.AI_MASTER_DIR && !args.version) throw new SyncError('--init needs --source <master checkout> or --version vX.Y.Z');
    const source = resolveSource(args.source, args.version);
    try {
      init({ targetDir: args.target, sourceDir: source.dir, profile: args.init, version: args.version ?? undefined });
    } finally {
      source.cleanup();
    }
    return;
  }
  const { version } = readManifest(args.target);
  const source = resolveSource(args.source, version);
  try {
    // --mode runs here, in the outer script, before the hand-over: it edits the manifest, and the sync below applies it.
    if (args.mode) changeMode({ targetDir: args.target, sourceDir: source.dir, mode: args.mode });
    // Hand over to the fetched version's own script, so an upgrade runs the new code in one go.
    // The handed-over script compares equal with itself, so this never loops.
    const fetched = path.join(source.dir, 'sync', 'sync.mjs');
    if (fs.existsSync(fetched) && !fs.readFileSync(fetched).equals(fs.readFileSync(SCRIPT_PATH))) {
      const argv = [fetched, '--source', source.dir, '--target', args.target, ...(args.dryRun ? ['--dry-run'] : [])];
      const child = spawnSync(process.execPath, argv, { stdio: 'inherit' });
      if (child.error) throw new SyncError(`could not run ${fetched}: ${child.error.message}`);
      process.exitCode = child.status ?? 1;
      return;
    }
    sync({ targetDir: args.target, sourceDir: source.dir, dryRun: args.dryRun });
  } finally {
    source.cleanup();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  try {
    main();
  } catch (err) {
    console.error(`ai-master: ${err instanceof SyncError ? err.message : err.stack}`);
    process.exit(1);
  }
}
