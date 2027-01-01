// The Table page on its own server (MF21.S2, D-274, D-305): this stands in for claude.ai's store and comments.
// scripts/cloud_table.py puts it before the page's own script, which reads `window.pantheonCloud` for its words.
(() => {
  const NARRATE = "Saved. Now send “Continue my turn” in your chat with the narrator. The scene appears here by itself.";
  const SECRET = "pantheon-cloud-key";
  const PRIVATE = "This Table is private. Open it with its private link.";

  // The key stays on this device; an unanswered move stays in its own tab. A browser can refuse to keep either.
  const store = (name) => name === SECRET ? localStorage : sessionStorage;
  const kept = (name) => { try { return store(name).getItem(name); } catch { return null; } };
  const keep = (name, value) => {
    try { if (value === null) store(name).removeItem(name); else store(name).setItem(name, value); return true; } catch { return false; }
  };

  // The private link ends in #key=...: a browser sends that part to nobody. It leaves the address bar once kept.
  const given = /^#key=([\w-]+)$/.exec(window.location ? window.location.hash : "");
  const secret = given ? given[1] : kept(SECRET) || "";
  if (given && keep(SECRET, secret)) window.history.replaceState(null, "", window.location.pathname);

  const ask = (path, ms, headers = {}, body = undefined) => fetch(path, {
    method: body === undefined ? "GET" : "POST", cache: "no-store", signal: AbortSignal.timeout(ms),
    headers: { ...headers, ...(secret ? { "X-Table-Key": secret } : {}), ...(body === undefined ? {} : { "Content-Type": "application/json", "X-Table": "play" }) },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });

  const banner = document.createElement("div");
  banner.style.cssText = "position:sticky;top:0;z-index:9999;text-align:center;padding:9px;background:#173832;color:#fff7df;font:16px system-ui";
  banner.hidden = true;
  banner.setAttribute("role", "status");
  document.body.prepend(banner);
  const say = (words) => { banner.textContent = words; banner.hidden = !words; };

  // What the page shows now. A move is sent from this screen, and a read that comes late never replaces it.
  let shown = null;
  async function read(tag) {
    const reply = await ask("/screen", 10000, tag ? { "If-None-Match": tag } : {});
    if (reply.status === 401) throw { says: PRIVATE };
    if (tag && reply.status === 304) return null;
    if (!reply.ok) throw new Error("no screen");
    const screen = await reply.json(), snap = { exists: true, data: () => screen, tag: reply.headers.get("ETag") };
    snap.shown = () => { shown = snap; };
    return snap;
  }
  const same = (a, b) => JSON.stringify(a.data()) === JSON.stringify(b.data());

  const none = { exists: false, data: () => null }; // There is one run here, so no list of runs.
  const doc = (path) => path === "game/runs" ? { get: async () => none, onSnapshot(next) { next(none); return () => {}; } } : {
    get: () => read(),
    onSnapshot(next) {
      let stopped = false, timer = 0, whole = true;
      shown = null;
      async function poll() {
        const before = shown;
        try {
          const snap = await read(whole || !before ? null : before.tag);
          if (stopped) return;
          whole = false;
          say("");
          if (snap && before === shown && !(before && same(before, snap))) next(snap);
        } catch (e) {
          if (stopped) return;
          whole = true;
          say((e && e.says) || "Reconnecting to the Table…");
        }
        timer = setTimeout(poll, 2000);
      }
      poll();
      return () => { stopped = true; clearTimeout(timer); };
    },
  };

  // A move whose answer was lost is sent again under the same id, also after a reload, so it is played once.
  const MOVE = "pantheon-cloud-request";
  let move = null;
  try { move = JSON.parse(kept(MOVE)); } catch {}
  const remember = (m) => { move = m; keep(MOVE, m && JSON.stringify(m)); };
  const WHY = {
    401: PRIVATE,
    403: PRIVATE,
    409: "The story has moved on. Look at what the page shows now.",
    422: "It did not go through, and nothing changed.",
    423: "Your last move still waits for its scene. Send “Continue my turn” in your chat with the narrator first.",
  };
  const comments = {
    canSendToClaude: async () => "available",
    anchorFor: async () => null,
    async sendToClaude({ text }) {
      const version = shown ? shown.data().version : 0;
      if (!move || move.version !== version || move.text !== text) {
        remember({ id: Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) => n.toString(16).padStart(2, "0")).join(""), version, text });
      }
      const mine = move, reply = await ask("/move", 60000, {}, mine);
      if (reply.status === 503) throw { lost: true, says: "It was cut off. Ask the narrator to check your last move before you send another." };
      if (reply.status >= 500) throw new Error("no answer");
      const said = await reply.json();
      if (move === mine) remember(null);
      if (reply.status === 422 && said.told) return { threadId: "cloud" }; // The page's own note says why.
      if (!reply.ok) throw { lost: false, says: WHY[reply.status] || "The page could not send it." };
      if (said.id !== mine.id) throw new Error("another answer");
      return { threadId: "cloud" };
    },
  };

  // D-279: the told story, chapter by chapter, and as one file.
  function chapters(s, el) {
    const box = el("details", "chapters"), status = el("div", "sub");
    status.setAttribute("role", "status");
    box.append(el("summary", null, "Read it as a novel"), status);
    if (s.in_progress || s.check_move) { status.textContent = "You can read it once this turn is over."; return box; }
    let asked = false;
    box.addEventListener("toggle", async () => {
      if (!box.open || asked) return;
      asked = true;
      status.textContent = "Opening the story…";
      try {
        const reply = await ask("/chapters", 30000, {}, { version: s.version });
        if (!reply.ok) throw new Error("no story");
        const book = await reply.json();
        if (!book.chapters.length) { status.textContent = "The first chapter appears once the opening has been told."; return; }
        const pick = el("select"), text = el("article"), save = el("button", null, "Save the whole story");
        pick.setAttribute("aria-label", "Chapter");
        book.chapters.forEach((_, i) => pick.add(new Option(`Chapter ${i + 1}`, i)));
        pick.selectedIndex = book.chapters.length - 1;
        const turnTo = () => {
          const c = book.chapters[pick.selectedIndex];
          status.textContent = `${c.date} · ${c.words.toLocaleString()} words`;
          text.replaceChildren(...c.paragraphs.map((p) => p === "* * *" ? el("hr") : el("p", null, p)));
        };
        pick.addEventListener("change", turnTo);
        turnTo();
        save.type = "button";
        save.addEventListener("click", () => {
          const link = el("a"), url = URL.createObjectURL(new Blob([book.markdown], { type: "text/markdown;charset=utf-8" }));
          link.href = url; link.download = `Pantheon-turn-${s.turn}.md`;
          link.click();
          setTimeout(() => URL.revokeObjectURL(url), 30000);
        });
        box.append(pick, save, text);
      } catch {
        asked = false;
        status.textContent = "The story could not be opened. Tap Refresh, then open it again.";
      }
    });
    return box;
  }

  // The page's words where claude.ai's narrator would come by itself: here the player asks for each scene.
  window.pantheonCloud = {
    chapters,
    waits: (s, posted) => !posted && !(s && s.in_progress) ? "Saving your move…" : s && s.in_progress && !s.preview && (!s.note || posted) ? NARRATE : "Saved. This page updates by itself in a moment.",
    told: "The result is saved. Its story comes once you send “Continue my turn” in your chat with the narrator.",
    linked: "Scenes come from your chat with the narrator.",
  };
  window.claude = { use: async (what) => what === "db" ? { doc } : comments };
})();
