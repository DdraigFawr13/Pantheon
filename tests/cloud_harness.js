// Runs scripts/cloud_table.js for tests/test_cloud_adapter.py: a page in little, with one poll's timer at a
// time and a server that the test answers for.
const assert = require("node:assert/strict"), vm = require("node:vm"), fs = require("node:fs");
const code = fs.readFileSync(process.argv[1], "utf8");
const V1 = { version: "t:1", turn: 1, in_progress: false }, V2 = { version: "t:2", turn: 1, in_progress: true };
function open(store, hash = "") {
  const t = { asked: [], shown: [], timers: [], answer: null, banner: {} };
  const tab = { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; }, removeItem: (k) => { delete store[k]; } };
  const window = { location: { hash, pathname: "/" }, history: { replaceState: (a, b, to) => { t.bar = to; } } };
  const el = () => Object.assign(t.banner, { style: {}, setAttribute() {} });
  const fetch = async (path, o) => { t.asked.push({ path, ...o, body: o.body && JSON.parse(o.body) }); return t.answer(path, o); };
  vm.runInNewContext(code, { window, sessionStorage: tab, localStorage: tab, fetch, AbortSignal, crypto, console, URL, Blob,
    document: { createElement: el, body: { prepend() {} } }, setTimeout: (f) => t.timers.push(f), clearTimeout() {} });
  t.cloud = window.pantheonCloud; t.claude = window.claude;
  return t;
}
const reply = (status, body, tag = "") => ({ status, ok: status < 300, json: async () => body, headers: { get: () => tag } });
const rest = () => new Promise((r) => setImmediate(r));
const show = (t) => (snap) => { if (snap.shown) snap.shown(); t.shown.push(snap.data()); };
async function on(t, screen = V1) {
  t.answer = () => reply(200, screen, "one");
  (await t.claude.use("db")).doc("game/screen").onSnapshot(show(t));
  await rest();
  t.say = (text) => t.claude.use("comments").then((c) => c.sendToClaude({ text })).then(() => "sent", (e) => e);
  t.tick = async () => { t.timers.pop()(); await rest(); };
  return t;
}
const sent = (t) => t.asked.filter((a) => a.path === "/move").map((a) => a.body);
