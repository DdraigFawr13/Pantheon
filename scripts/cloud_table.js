// Adapt the original Table's document and comment interfaces to a single Cloud run.
(() => {
  window.pantheonCloud = true;
  let version;
  window.chapterReader = (s, el) => {
    const reader = el("details", "chapter-reader");
    reader.append(el("summary", null, "Read chapters & export"));
    const status = el("div", "sub");
    status.setAttribute("role", "status");
    reader.append(status);
    if (s.in_progress || s.check_move) {
      status.textContent = "Chapters will be available once the current move is settled.";
      return reader;
    }
    let loading = false;
    reader.addEventListener("toggle", async () => {
      if (!reader.open || loading) return;
      loading = true;
      status.textContent = "Gathering the story…";
      try {
        const response = await fetch("/chapters", {
          method: "POST", headers: {"Content-Type":"application/json", "X-Table":"play"},
          body: JSON.stringify({version:s.version}), cache:"no-store"
        });
        if (!response.ok) throw Error();
        const book = await response.json();
        if (!reader.isConnected || s.version !== version) return;
        if (!book.chapters.length) {
          status.textContent = "Your first chapter will appear after the opening scene begins.";
          return;
        }
        const pick = el("select");
        pick.setAttribute("aria-label", "Read chapter");
        book.chapters.forEach((chapter, i) => pick.add(new Option("Chapter " + (i+1), i)));
        pick.selectedIndex = book.chapters.length - 1;
        const page = el("article");
        const read = () => {
          const chapter = book.chapters[pick.selectedIndex];
          status.textContent = chapter.date + " · " + chapter.words.toLocaleString() + " words";
          page.replaceChildren(...chapter.paragraphs.map(p => p === "* * *" ? el("hr") : el("p", null, p)));
        };
        pick.onchange = read;
        read();
        const save = el("button", null, "Download full story (.md)");
        save.type = "button";
        save.onclick = () => {
          if (!reader.isConnected || version !== s.version) return;
          const file = new Blob([book.markdown], {type:"text/markdown;charset=utf-8"});
          const link = el("a");
          link.href = URL.createObjectURL(file);
          link.download = "Pantheon-turn-" + s.turn + ".md";
          link.click();
          setTimeout(() => URL.revokeObjectURL(link.href), 30000);
        };
        reader.append(pick, save, page);
      } catch {
        loading = false;
        status.textContent = "Couldn’t load the story. Refresh the Table and reopen the chapters.";
      }
    });
    return reader;
  };

  const banner = document.createElement("div");
  banner.style.cssText = "position:sticky;top:0;z-index:9999;text-align:center;padding:9px;background:#173832;color:#fff7df;font:15px system-ui";
  banner.hidden = true;
  banner.setAttribute?.("role", "status");
  document.body.prepend(banner);
  const warning = "Move interrupted. Ask ChatGPT to check your last move before sending another.";
  let reviewing = false;
  const show = s => {
    reviewing = Boolean(s.check_move);
    banner.hidden = !s.check_move;
    if (reviewing) banner.textContent = warning;
    version = s.version;
  };
  // A validator belongs to one subscription. Explicit refresh always reads the full screen.
  const readScreen = async tag => {
    const headers = tag ? {"If-None-Match":tag} : {};
    const response = await fetch("/screen", {headers, cache:"no-store", signal:AbortSignal.timeout(10000)});
    if (tag && response.status === 304) return null;
    if (!response.ok) throw Error();
    const screen = await response.json();
    return {exists:true, data:()=>screen, tag:response.headers?.get("ETag")};
  };
  // One Cloud screen. A manual refresh can overtake a poll while it is in flight.
  let displayed;
  const accept = snap => {
    show(snap.data());
    displayed = snap;
  };
  const doc = path => {
    if (path === "game/runs") return {
      get:async()=>({exists:false}),
      onSnapshot(next) { next({exists:false}); return ()=>{}; }
    };
    return {
      async get() {
        const snap = await readScreen();
        return {...snap, onDisplay:()=>accept(snap)};
      },
      onSnapshot(next) {
        let stopped = false, timer;
        displayed = undefined;
        async function poll(){
          const before = displayed;
          try {
            const snap = await readScreen(before?.tag);
            if (stopped) return;
            if (snap && before === displayed) {
              // Older hosts and proxies can omit validators.
              if (!before || (snap.tag ? snap.tag !== before.tag :
                   JSON.stringify(snap.data()) !== JSON.stringify(before.data()))) {
                next(snap);
                accept(snap);
              }
            }
          } catch {
            if (stopped) return;
            if (displayed === before) {
              banner.hidden=false;
              banner.textContent=(reviewing ? warning + " " : "") + "Reconnecting to the Table…";
              displayed=undefined;
            }
          }
          if(!stopped) timer=setTimeout(poll,2000);
        }
        poll();
        return ()=>{stopped=true;clearTimeout(timer)};
      }
    };
  };
  // An ambiguous retry must carry the original id, including after a reload.
  const key = "pantheon-cloud-request";
  let pending;
  try { pending = JSON.parse(sessionStorage.getItem(key)); } catch {}
  const remember = move => {
    pending = move;
    try {
      if (move) sessionStorage.setItem(key, JSON.stringify(move));
      else sessionStorage.removeItem(key);
    } catch {}
  };
  const comments = {
    canSendToClaude:async()=>"available", anchorFor:async()=>null,
    async sendToClaude({text}){
      if (!pending || pending.version !== version || pending.text !== text) {
        const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2,"0")).join("");
        remember({id, text, version});
      }
      const move = pending;
      const r = await fetch("/move", {method:"POST", headers:{"Content-Type":"application/json","X-Table":"play"},
        body:JSON.stringify(move), signal:AbortSignal.timeout(30000)});
      const receipt = await r.json();
      if (receipt.id !== move.id) throw {code:"unconfirmed"};
      if (r.status === 503) throw {code:"inspect_move"};
      if (r.status >= 500) throw {code:"unconfirmed"};
      if (pending === move) remember(null);
      if (!r.ok) throw {code:r.status === 409 ? "stale_move" : "invalid"};
      return {threadId:"cloud"};
    }
  };
  window.claude={use:async key=>key==="db"?{doc}:comments};
})();
