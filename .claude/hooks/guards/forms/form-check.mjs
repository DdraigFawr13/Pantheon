#!/usr/bin/env node
// form-check: checks one owner-form round against its type in form-types.json (docs/specs/form-templates.md, J1, C1-C13; D-099).
// Usage: node form-check.mjs <file>. The file holds a round config, or a round document {config, status, at}.
// Prints `ok <type> <round> (types v<version>)` and exits 0; or one `<path>: <problem> (C<n>)` line per problem and exits 1;
// exits 2 when the file can't be read. Plain Node, no dependencies, so every mode's guards can import `check`.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const TYPES_URL = new URL('./form-types.json', import.meta.url);
export const loadTypes = () => JSON.parse(readFileSync(TYPES_URL, 'utf8'));

const ITEM_FIELDS = {
  single: ['type', 'id', 'q', 'why', 'opts', 'note'],
  multi: ['type', 'id', 'q', 'why', 'opts', 'note'],
  text: ['type', 'id', 'q', 'why'],
  priority: ['type', 'id', 'name', 'desc', 'tag', 'note'],
  keep: ['type', 'id', 'name', 'desc', 'tag', 'note'],
  reply: ['type', 'id', 'title', 'body', 'take', 'sev', 'src'],
  info: ['type', 'html'],
};
const REQUIRED = {
  single: ['id', 'q', 'opts'], multi: ['id', 'q', 'opts'], text: ['id', 'q'],
  priority: ['id', 'name'], keep: ['id', 'name'], reply: ['id', 'title', 'body', 'take'], info: ['html'],
};
const STRING_FIELDS = ['id', 'q', 'why', 'name', 'desc', 'tag', 'title', 'body', 'take', 'sev', 'src', 'html', 'check'];
const SECTION_FIELDS = ['id', 'title', 'sub', 'notes', 'items'];
const ID_RE = /^[A-Za-z][A-Za-z0-9_-]{0,39}$/;
const CHECK_RE = /^(J[0-9]+|D-[0-9]+)$/;
const NOT_SURE = /\b(not sure|unsure|don'?t know|no idea|undecided)\b/i;
const MISSED = 'What did I miss?';

const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const q = (s) => JSON.stringify(s);
const range = ([a, b]) => (a === b ? `${a}` : `${a}-${b}`);
const inRange = (n, [a, b]) => n >= a && n <= b;
const optText = (o) => (typeof o === 'string' ? o : isObj(o) ? o.t : undefined);
const recCount = (opts) => (Array.isArray(opts) ? opts.filter((o) => isObj(o) && o.rec === 1).length : 0);
const typesOf = (rule) => [].concat(rule.type);

/** Problems for one round config; [] when it fits its type. Each line is `<path>: <problem> (C<n>)`. */
export function check(config, types) {
  const out = [];
  const add = (path, msg) => out.push(`${path}: ${msg}`);
  if (!isObj(config)) return [`config: not an object (C1)`];
  if (typeof config.type !== 'string') return [`config: missing "type" (C1)`];
  const type = types.types[config.type];
  if (!type || !Object.hasOwn(types.types, config.type)) return [`config: type ${q(config.type)} is not a form type (C1)`];
  const flags = type.flags || [];

  // C1: the fields and flags.
  for (const k of ['round', 'heading', 'intro', 'sections']) if (!(k in config)) add('config', `missing ${q(k)} (C1)`);
  for (const k of Object.keys(config)) {
    if (['type', 'round', 'heading', 'intro', 'sections'].includes(k)) continue;
    if (!flags.includes(k)) add('config', `field ${q(k)} is not allowed for type ${q(config.type)} (C1)`);
    else if (config[k] !== true) add('config', `flag ${q(k)} must be true or absent (C1)`);
  }
  const on = (flag) => config[flag] === true;
  if ('heading' in config && (typeof config.heading !== 'string' || !config.heading.trim())) add('heading', 'must be a non-empty string (C1)');

  // C2: the round id.
  if ('round' in config) {
    const re = new RegExp(`^${config.type}(-[a-z0-9]+)*-[0-9]+$`);
    if (typeof config.round !== 'string' || !re.test(config.round)) add('round', `${q(config.round)} must look like ${config.type}-1 or ${config.type}-<slug>-1 (C2)`);
  }

  // C3: the intro and its done phrase.
  if ('intro' in config) {
    const intro = config.intro;
    if (!Array.isArray(intro) || intro.length < 1 || intro.length > 3) add('intro', 'needs 1-3 strings (C3)');
    else {
      intro.forEach((s, i) => { if (typeof s !== 'string') add(`intro[${i}]`, 'not a string (C3)'); });
      const last = intro[intro.length - 1];
      if (typeof last === 'string' && !last.includes(`"${type.done}"`)) add(`intro[${intro.length - 1}]`, `must contain "${type.done}" in ASCII double quotes (C3)`);
    }
  }

  if (!('sections' in config)) return out;
  if (!Array.isArray(config.sections)) { add('sections', 'not a list (C4)'); return out; }
  const secs = config.sections;

  // C4: sections in the type's order, with the type's ids.
  const expected = type.sections.filter((s) => !s.when || on(s.when)).concat([{ id: 'missed', missed: true }]);
  const allIds = new Set(type.sections.map((s) => s.id).concat('missed'));
  const matched = new Map(); // config index -> section rule
  let e = 0;
  secs.forEach((s, i) => {
    const p = `sections[${i}]`;
    if (!isObj(s)) { add(p, 'not an object (C4)'); return; }
    if (typeof s.id !== 'string' || !s.id) { add(p, 'no id (C4)'); return; }
    if (!expected.some((x) => x.id === s.id)) {
      add(p, allIds.has(s.id) ? `section ${q(s.id)} needs flag ${q(type.sections.find((x) => x.id === s.id)?.when)} (C4)` : `unknown section ${q(s.id)} for type ${q(config.type)} (C4)`);
      return;
    }
    let k = e;
    while (k < expected.length && expected[k].id !== s.id) k++;
    if (k === expected.length) { add(p, `section ${q(s.id)} is out of order or repeated (C4)`); return; }
    for (; e < k; e++) if (!expected[e].optional) add('sections', `missing section ${q(expected[e].id)} (C4)`);
    matched.set(i, expected[k]);
    e = k + 1;
  });
  for (; e < expected.length; e++) if (!expected[e].optional) add('sections', `missing section ${q(expected[e].id)} (C4)`);

  // C11: the last section is "missed".
  const last = secs[secs.length - 1];
  if (!isObj(last) || last.id !== 'missed') add('sections', `the last section must be "missed" (C11)`);

  // Items, section by section.
  const seenIds = new Map();
  const fixedItems = new Set();
  let counted = 0;
  secs.forEach((s, i) => {
    if (!isObj(s)) return;
    const p = `sections[${i}]`;
    for (const k of Object.keys(s)) if (!SECTION_FIELDS.includes(k)) add(p, `field ${q(k)} is not allowed on a section (C4)`);
    if (typeof s.title !== 'string' || !s.title.trim()) add(`${p}.title`, 'must be a non-empty string (C4)');
    if ('notes' in s && typeof s.notes !== 'boolean') add(`${p}.notes`, 'must be true or false (C4)');
    if (!Array.isArray(s.items)) { add(`${p}.items`, 'not a list (C5)'); return; }
    const rule = matched.get(i);
    s.items.forEach((it, j) => checkItem(it, `${p}.items[${j}]`, add, seenIds));
    if (!rule) return;
    if (rule.missed) return checkMissed(s, p, add);
    if (rule.veto) return checkVeto(s, p, rule.veto, add);
    if (rule.pairs) return checkPairs(s, p, rule, add);
    counted += checkRuns(s, p, rule, config, types, add, fixedItems);
  });
  // Counted questions in sections not matched (unknown) still count.
  secs.forEach((s, i) => {
    if (matched.has(i) || !isObj(s) || !Array.isArray(s.items)) return;
    counted += s.items.filter((it) => isObj(it) && ['single', 'multi'].includes(it.type)).length;
  });

  // C13: counted questions in the type's range.
  if (!inRange(counted, type.counted)) add('config', `${counted} counted question(s); type ${q(config.type)} allows ${range(type.counted)} (C13)`);
  return out;
}

// C5, C6, C7, C8, C10 and the generic part of C9, for one item wherever it is.
function checkItem(it, p, add, seenIds) {
  if (!isObj(it)) return add(p, 'not an object (C5)');
  if (!('type' in it)) return add(p, 'no "type" (C5)');
  const fields = ITEM_FIELDS[it.type];
  if (!fields) return add(p, `unknown item type ${q(it.type)} (C5)`);
  for (const k of Object.keys(it)) {
    if (k === 'check') continue; // allowed on trial measures only; checkRuns decides
    if (!fields.includes(k)) add(p, `field ${q(k)} is not allowed on ${q(it.type)} (C5)`);
  }
  for (const k of REQUIRED[it.type]) if (!(k in it)) add(p, `missing ${q(k)} (${k === 'id' ? 'C6' : 'C5'})`);
  for (const k of STRING_FIELDS) if (k in it && fields.concat('check').includes(k) && typeof it[k] !== 'string') add(`${p}.${k}`, 'must be a string (C5)');
  if ('note' in it && typeof it.note !== 'boolean') add(`${p}.note`, 'must be true or false (C5)');
  if (typeof it.sev === 'string' && it.sev.length > 20) add(`${p}.sev`, 'up to 20 characters (C5)');
  if (typeof it.id === 'string' && fields.includes('id')) {
    if (!ID_RE.test(it.id)) add(`${p}.id`, `${q(it.id)} must match ${ID_RE.source} (C6)`);
    else if (seenIds.has(it.id)) add(`${p}.id`, `${q(it.id)} is already used at ${seenIds.get(it.id)} (C6)`);
    else seenIds.set(it.id, p);
  }
  if (it.type === 'single' || it.type === 'multi') {
    if (!Array.isArray(it.opts)) { if ('opts' in it) add(`${p}.opts`, 'not a list (C5)'); return; }
    const seen = new Set();
    it.opts.forEach((o, k) => {
      const op = `${p}.opts[${k}]`;
      if (isObj(o)) {
        for (const f of Object.keys(o)) if (f !== 't' && f !== 'rec') add(op, `field ${q(f)} is not allowed on an option (C5)`);
        if ('rec' in o && o.rec !== 1) add(`${op}.rec`, 'must be 1 (C5)');
      } else if (typeof o !== 'string') return add(op, 'an option is a string or {t, rec: 1} (C5)');
      const t = optText(o);
      if (typeof t !== 'string' || !t.trim()) return add(op, 'needs text (C5)');
      if (seen.has(t)) add(op, `${q(t)} repeats (C7)`);
      seen.add(t);
      if (NOT_SURE.test(t)) add(op, `${q(t)} is a not-sure option (C8)`);
    });
    if (recCount(it.opts) > 0 && !(typeof it.why === 'string' && it.why.trim())) add(`${p}.why`, 'a question with a rec needs a why (C9)');
  }
}

function checkRec(it, p, rule, add) {
  const n = recCount(it.opts);
  if (rule === 'required' && n !== 1) add(`${p}.opts`, `needs exactly one rec, found ${n} (C9)`);
  else if (rule === 'none' && n !== 0) add(`${p}.opts`, `no rec allowed here, found ${n} (C9)`);
  else if ((rule === undefined || rule === 'optional') && n > 1) add(`${p}.opts`, `at most one rec, found ${n} (C9)`);
}

function checkOptCount(it, p, r, add) {
  if (Array.isArray(it.opts) && !inRange(it.opts.length, r)) add(`${p}.opts`, `needs ${range(r)} options, found ${it.opts.length} (C7)`);
}

function checkFixed(it, p, id, fixed, recRule, add) {
  if (it.type !== fixed.type) add(`${p}.type`, `must be ${q(fixed.type)} for fixed item ${q(id)} (C9)`);
  if (it.q !== fixed.q) add(`${p}.q`, `must be ${q(fixed.q)} word for word (C9)`);
  if (fixed.type !== 'single') return;
  const texts = Array.isArray(it.opts) ? it.opts.map(optText) : [];
  if (fixed.opts) {
    if (texts.length !== fixed.opts.length || texts.some((t, k) => t !== fixed.opts[k])) add(`${p}.opts`, `must be ${fixed.opts.map(q).join(' / ')} word for word (C9)`);
  } else if (fixed.optsPrefix) {
    const m = new RegExp(fixed.optsMatch);
    const ok = texts.length === fixed.optsPrefix.length && texts.every((t, k) => typeof t === 'string' && t.startsWith(fixed.optsPrefix[k]) && m.test(t));
    if (!ok) add(`${p}.opts`, `must be ${fixed.optsPrefix.length} options starting ${fixed.optsPrefix.join(', ')}, each with a cost like $1 (C9)`);
  }
  checkRec(it, p, recRule, add);
}

// A section of runs: each item rule takes a run of items of its type, then the fixed items in order.
function checkRuns(s, p, rule, config, types, add, fixedItems) {
  let fixedIds = rule.fixed || [];
  for (const [flag, ids] of Object.entries(rule.fixedWith || {})) if (config[flag] === true) fixedIds = ids;
  fixedIds = fixedIds.filter((id) => !(rule.unless && rule.unless[id] && config[rule.unless[id]] === true));
  const items = s.items;
  let j = 0;
  let counted = 0;
  const isView = (k) => {
    const it = items[k], next = items[k + 1];
    return rule.view && isObj(it) && it.type === 'text' && typeof it.id === 'string' && it.id.endsWith('-view')
      && isObj(next) && ['single', 'multi'].includes(next.type) && next.id === it.id.slice(0, -5);
  };
  for (const r of rule.items || []) {
    const allowed = typesOf(r);
    let n = 0;
    while (j < items.length && n < r.count[1]) {
      if (isView(j)) { j++; continue; }
      const it = items[j];
      if (!isObj(it) || !allowed.includes(it.type) || fixedIds.includes(it.id)) break;
      const ip = `${p}.items[${j}]`;
      if (r.id && it.id !== r.id) add(`${ip}.id`, `must be ${q(r.id)} (C4)`);
      if (it.type === 'single' || it.type === 'multi') {
        checkOptCount(it, ip, r.opts || [2, 5], add);
        checkRec(it, ip, r.rec, add);
        if (it.note === false) add(`${ip}.note`, 'only a veto list may drop its notes box (C10)');
        counted++;
      }
      if (r.check) {
        if (!('check' in it)) add(ip, 'a trial measure needs "check" (C5)');
        else if (typeof it.check === 'string' && !CHECK_RE.test(it.check)) add(`${ip}.check`, `${q(it.check)} must look like J7 or D-048 (C5)`);
      } else if ('check' in it) add(ip, `field "check" is not allowed on ${q(it.type)} (C5)`);
      n++; j++;
    }
    if (n < r.count[0]) add(`${p}.items`, `needs ${range(r.count)} ${allowed.map(q).join(' or ')} item(s), found ${n} (C4)`);
  }
  for (const id of fixedIds) {
    const it = items[j];
    if (!isObj(it) || it.id !== id) { add(j < items.length ? `${p}.items[${j}]` : `${p}.items`, `expected fixed item ${q(id)} (C4)`); continue; }
    fixedItems.add(it);
    checkFixed(it, `${p}.items[${j}]`, id, types.fixed[id], (rule.rec || {})[id], add);
    j++;
  }
  for (; j < items.length; j++) {
    const it = items[j];
    if (!isObj(it) || !ITEM_FIELDS[it.type]) continue; // already reported by checkItem
    add(`${p}.items[${j}]`, `item type ${q(it.type)} is not allowed here (C5)`);
    if (['single', 'multi'].includes(it.type)) counted++;
  }
  if (rule.firstLink && isObj(items[0]) && items[0].type === 'info' && !/href="https?:\/\//.test(items[0].html || '')) add(`${p}.items[0].html`, 'the first card must hold the mock-up link (C4)');
  return counted;
}

function checkPairs(s, p, rule, add) {
  const [a, b] = rule.pairs;
  s.items.forEach((it, j) => {
    const want = j % 2 === 0 ? a : b;
    if (!isObj(it) || it.type !== want) add(`${p}.items[${j}]`, `expected ${q(want)}: ${a} and ${b} pairs, ${a} first (C4)`);
  });
  const pairs = Math.floor(s.items.length / 2);
  if (s.items.length % 2 || !inRange(pairs, rule.count)) add(`${p}.items`, `needs ${range(rule.count)} ${a} + ${b} pairs, found ${s.items.length} item(s) (C4)`);
}

function checkVeto(s, p, veto, add) {
  if (s.title !== veto.title) add(`${p}.title`, `must be ${q(veto.title)} (C12)`);
  if (s.notes !== false) add(`${p}.notes`, 'must be false (C12)');
  if (s.items.length !== 1) return add(`${p}.items`, `needs one "multi" item, found ${s.items.length} (C12)`);
  const it = s.items[0], ip = `${p}.items[0]`;
  if (!isObj(it)) return;
  if (it.type !== 'multi') add(`${ip}.type`, 'must be "multi" (C12)');
  if (it.id !== 'veto') add(`${ip}.id`, 'must be "veto" (C12)');
  if (it.q !== veto.title) add(`${ip}.q`, `must be ${q(veto.title)} (C12)`);
  if (typeof it.why !== 'string' || !it.why.startsWith('Blank means')) add(`${ip}.why`, 'must start "Blank means" (C12)');
  if (Array.isArray(it.opts) && !inRange(it.opts.length, veto.opts)) add(`${ip}.opts`, `needs ${range(veto.opts)} options, found ${it.opts.length} (C12)`);
  if (recCount(it.opts) > 0) add(`${ip}.opts`, 'a veto list has no rec (C12)');
}

function checkMissed(s, p, add) {
  if (s.title !== MISSED) add(`${p}.title`, `must be ${q(MISSED)} (C11)`);
  if (s.notes !== false) add(`${p}.notes`, 'must be false (C11)');
  const it = s.items[0];
  if (s.items.length !== 1 || !isObj(it) || it.type !== 'text' || it.id !== 'missed' || it.q !== MISSED) {
    add(`${p}.items`, `needs one "text" item, id "missed", q ${q(MISSED)} (C11)`);
  }
}

/** Problems for a file's value: a round document ({config, status, at}) or a bare config. */
export function checkValue(value, types) {
  if (isObj(value) && 'config' in value) {
    const out = check(value.config, types);
    if (value.status !== 'open' && value.status !== 'closed') out.push(`status: must be "open" or "closed"`);
    if (typeof value.at !== 'number' || !Number.isFinite(value.at)) out.push('at: must be a number');
    return out;
  }
  return check(value, types);
}

/** The CLI as a function: returns { code, lines }. */
export function run(args, types = loadTypes()) {
  if (args.length < 1) return { code: 2, lines: ['usage: form-check.mjs <file>'] };
  let value;
  try { value = JSON.parse(readFileSync(args[0], 'utf8')); }
  catch (err) { return { code: 2, lines: [`${args[0]}: can't read: ${err.message}`] }; }
  const problems = checkValue(value, types);
  if (problems.length) return { code: 1, lines: [...problems, `form-check: ${problems.length} problem(s); fix the config, never form-types.json`] };
  const config = isObj(value) && 'config' in value ? value.config : value;
  return { code: 0, lines: [`ok ${config.type} ${config.round} (types v${types.version})`] };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const { code, lines } = run(process.argv.slice(2));
  (code === 2 ? process.stderr : process.stdout).write(lines.join('\n') + '\n');
  process.exitCode = code;
}
