// form.check (docs/specs/form-templates.md J3; D-099): deny an ArtifactData write of a round to collection
// `rounds` that fails form-check, before it reaches the inbox page. A round is a document {config, status, at};
// `set` and an `update` that carries `config` are checked; closing a round (`update` without config), deletes,
// reads, other collections and other tools pass. Missing form-types.json throws, so the runtime fails open.
// form.page (J4, P1.M4.S4): deny an Artifact publish whose page, or a file in its `files` map, holds the retired
// per-round template's marker; rounds go to the project's inbox instead (F9). An unreadable file passes.
// Synced from AI-Master-Instructions (hook/guards); edit it there.
import fs from 'node:fs';
import path from 'node:path';
import { check, checkValue, loadTypes } from '../forms/form-check.mjs';

export const COLLECTION = 'rounds';
export const UNREADABLE = "can't read the round config";
export const MARKER = 'planning-interview form template';
export const RETIRED = "per-round form pages are retired; write the round to the project's inbox (planning-interview)";
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);

/** The data a write sends: `data` (an object, or JSON text) or the file at `file_path`, read against cwd. Throws when unreadable. */
function dataOf(w, cwd) {
  if (typeof w.file_path === 'string' && w.file_path) {
    return JSON.parse(fs.readFileSync(path.resolve(cwd ?? '.', w.file_path), 'utf8'));
  }
  return typeof w.data === 'string' ? JSON.parse(w.data) : w.data;
}

/** Problem lines for one write ({op, collection, data | file_path}); null when it isn't checked. Throws UNREADABLE. */
function problems(w, cwd, types) {
  if (!isObj(w) || w.collection !== COLLECTION || (w.op !== 'set' && w.op !== 'update')) return null;
  let data;
  try {
    data = dataOf(w, cwd);
  } catch {
    throw new Unreadable();
  }
  if (w.op === 'update') return isObj(data) && 'config' in data ? check(data.config, types()) : null;
  if (!isObj(data) || !('config' in data)) return ['data: a round document needs "config", "status" and "at"'];
  return checkValue(data, types());
}

class Unreadable extends Error {}

/** True when the local file holds the old template's marker; false when it doesn't or can't be read. */
function holdsMarker(file, base) {
  if (typeof file !== 'string' || !file) return false;
  try {
    return fs.readFileSync(path.resolve(base, file), 'utf8').includes(MARKER);
  } catch {
    return false;
  }
}

/** The local files an Artifact publish sends: `file_path` (against cwd) and each `files` source (against `root`). */
function publishedFiles(ti, cwd) {
  const out = [[ti.file_path, cwd]];
  const root = typeof ti.root === 'string' && ti.root ? path.resolve(cwd, ti.root) : cwd;
  const files = ti.files;
  const sources = Array.isArray(files) ? files.map((f) => f?.path) : isObj(files) ? Object.entries(files).map(([k, v]) => (typeof v === 'string' ? v : isObj(v) ? v.from : null)) : [];
  for (const s of sources) out.push([s, root]);
  return out;
}

export const checks = [
  {
    id: 'form.check',
    rule: 'WS-03',
    mode: 'deny',
    events: ['PreToolUse'],
    tools: ['ArtifactData'],
    test(input) {
      const ti = input?.tool_input;
      if (!isObj(ti)) return null;
      const writes = ti.action === 'batch' ? (Array.isArray(ti.writes) ? ti.writes : []) : [{ ...ti, op: ti.action }];
      let cache;
      const types = () => {
        if (!cache) {
          try {
            cache = loadTypes();
          } catch (err) {
            throw new Error(`form.check: can't load form-types.json (${err.code ?? err.message})`);
          }
        }
        return cache;
      };
      for (const w of writes) {
        let lines;
        try {
          lines = problems(w, input.cwd, types);
        } catch (err) {
          if (err instanceof Unreadable) return UNREADABLE;
          throw err;
        }
        if (lines?.length) return `${lines.length} problem(s): ${lines.slice(0, 5).join('; ')}. Run form-check.mjs on the file and fix it.`;
      }
      return null;
    },
  },
  {
    id: 'form.page',
    rule: 'WS-03',
    mode: 'deny',
    events: ['PreToolUse'],
    tools: ['Artifact'],
    test(input) {
      const ti = input?.tool_input;
      if (!isObj(ti) || (ti.action !== undefined && ti.action !== 'publish')) return null;
      const cwd = input.cwd ?? '.';
      return publishedFiles(ti, cwd).some(([f, base]) => holdsMarker(f, base)) ? RETIRED : null;
    },
  },
];
