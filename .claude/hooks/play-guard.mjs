// Play guard (D-041). While data/.playing exists, this Claude Code session is the narrator, so it may
// see only what the API narrator sees: public files and `pantheon session` output. Secret and sealed
// canon stay out of its context (NAR-02, WLD-04). `uv run pantheon session stop` turns it off.
// It runs on every tool call (matcher "*") and denies by default: a tool not named below is off during play.
import { existsSync, readFileSync, realpathSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, join, relative, resolve } from "node:path";

const STOP = " To work on the code instead, run `uv run pantheon session stop` first.";
const root = real(process.env.CLAUDE_PROJECT_DIR || process.cwd());

function deny(reason) {
  process.stdout.write(
    JSON.stringify({
      hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: reason + STOP },
    }),
  );
}

// The real path, following symlinks; for a file not yet written, its real folder plus its name.
function real(path) {
  const full = resolve(path);
  try {
    return realpathSync(full);
  } catch {
    try {
      return join(realpathSync(dirname(full)), basename(full));
    } catch {
      return full;
    }
  }
}

// The path relative to the project root, with forward slashes, or null when it is outside the root.
function inside(path) {
  if (!path) return null;
  const rel = relative(root, real(resolve(root, path))).replaceAll("\\", "/");
  return rel === "" || rel.startsWith("..") || /^[a-zA-Z]:/.test(rel) ? null : rel;
}

// Public reading only: the narrator prompt, public canon at the top of world/, the save folder and this skill.
const READABLE = [/^prompts\/[^/]+$/, /^world\/[^/]+\.md$/, /^data\//, /^\.claude\/skills\/play\//];
// Session steps the play skill uses. `export` and `import` replace or write saves, so only scripts/saves.sh runs them;
// `invented` lists skills for a canon PR, which is code work. A test checks every step is here or named as refused.
const STEPS = new Set(["start", "stop", "status", "prompt", "recap", "tools", "setup", "create", "remake", "tap", "begin", "tool", "look", "narrate",
  "finish", "commit", "backfill", "abandon", "go", "choose", "swear", "refuse", "trial", "use", "equip", "unequip", "tune", "home", "sheet", "hooks",
  "screen", "inspect", "foresee", "reroll", "toll", "early", "luck", "way", "forget", "swear-off", "talent", "take-back", "fuse", "pick", "absorb", "fork", "timelines", "story-notes", "set", "companion", "beast", "story", "carry", "learn", "ready", "vow", "retire", "week", "note"]);
// Tools that read or write no project file.
const HARMLESS = new Set(["ArtifactComments", "AskUserQuestion", "ToolSearch", "TodoWrite", "TaskCreate", "TaskUpdate",
  "TaskList", "TaskGet", "ReadNotifications"]);

// Split a command into shell words. Null when any character could run another command or expand a path:
// operators, redirects, substitution, globs and escapes outside single quotes; `$`, backticks and `\` in double quotes.
// The one escape let through is `\'` outside quotes, a plain apostrophe: with it any message fits in single quotes.
function words(command) {
  const out = [];
  let word = "";
  let started = false;
  let quote = null;
  for (let at = 0; at < command.length; at++) {
    const ch = command[at];
    if (quote === "'") {
      if (ch === "'") quote = null;
      else word += ch;
      continue;
    }
    if (quote === '"') {
      if (ch === '"') quote = null;
      else if ("$`\\".includes(ch)) return null;
      else word += ch;
      continue;
    }
    if (ch === "\\" && command[at + 1] === "'") {
      word += "'";
      started = true;
      at++;
    } else if (ch === "'" || ch === '"') {
      quote = ch;
      started = true;
    } else if (ch === " " || ch === "\t") {
      if (started) out.push(word);
      word = "";
      started = false;
    } else if (/[;&|<>()`$\\*?[\]{}~!#\n\r]/.test(ch)) {
      return null;
    } else {
      word += ch;
      started = true;
    }
  }
  if (quote) return null;
  if (started) out.push(word);
  return out;
}

function bashAllowed(command) {
  const w = words(command.trim());
  if (!w || w.length === 0) return false;
  // The player's own words may say "a secret door"; anywhere else the words can only be a path.
  const spoken = w.some((x, n) => x === "session" && (w[n + 1] === "begin" || w[n + 1] === "create" || w[n + 1] === "note" || w[n + 1] === "tap"));
  if (!spoken && /secret|sealed/i.test(command)) return false;
  if (w[0] === "scripts/saves.sh") {
    // `pull` and `push` may name a run (D-149), `delete` and `restore` must (D-192); `list` takes nothing.
    if (w.length === 2) return ["pull", "push", "list"].includes(w[1]);
    return w.length === 4 && ["pull", "push", "delete", "restore"].includes(w[1]) && w[2] === "--run" && /^[A-Za-z0-9][A-Za-z0-9-]{0,31}$/.test(w[3]);
  }
  let i = w[0] === "uv" && w[1] === "run" ? 2 : -1;
  if (i < 0) return false;
  if (w[i] === "-q") i++;
  if (w[i] !== "pantheon" || w[i + 1] !== "session" || !STEPS.has(w[i + 2])) return false;
  // Steps that take a file read or write it only in the save folder.
  // argparse also takes `--file=path` and a shortened `--fi path`, so every form of it is checked.
  for (let n = i + 3; n < w.length; n++) {
    if (!/^--fi/.test(w[n])) continue;
    const [flag, joined] = w[n].split(/=(.*)/s);
    if (flag !== "--file" || !(inside(joined ?? w[n + 1]) || "").startsWith("data/")) return false;
  }
  const paths = { narrate: 1, screen: 1, finish: 2 }[w[i + 2]];
  if (paths) {
    const files = w.slice(i + 3);
    return files.length === paths && files.every((f) => (inside(f) || "").startsWith("data/"));
  }
  return true;
}

// Long output of an allowed command, which Claude Code saves under ~/.claude/projects/<project>/<session>/tool-results/.
function savedOutput(path) {
  const projects = real(join(homedir(), ".claude", "projects"));
  const rel = relative(projects, real(path)).replaceAll("\\", "/");
  return /^[^/.][^/]*\/[^/.][^/]*\/tool-results\/[^/]+\.txt$/.test(rel);
}

function verdict(event) {
  const input = event.tool_input || {};
  const tool = event.tool_name;
  if (HARMLESS.has(tool)) return null;
  switch (tool) {
    case "Bash":
      return bashAllowed(input.command || "") ? null : "During play, Bash runs only `uv run pantheon session <step>` and `scripts/saves.sh pull|push [--run <name>]|delete|restore --run <name>|list`.";
    case "Read": {
      if (input.file_path && savedOutput(input.file_path)) return null;
      const rel = inside(input.file_path);
      return rel !== null && READABLE.some((r) => r.test(rel)) ? null : "During play, only public files may be read (prompts/, world/*.md, data/, the play skill).";
    }
    case "Write":
    case "Edit": {
      const rel = inside(input.file_path);
      return rel !== null && rel.startsWith("data/") ? null : "During play, only files under data/ may be written.";
    }
    case "ArtifactData": {
      // The game page's screen doc. A file sent to the page's database must come from the save folder.
      const files = [input.file_path, ...(input.writes || []).map((w) => w && w.file_path)].filter(Boolean);
      return files.every((f) => (inside(f) || "").startsWith("data/")) ? null : "During play, ArtifactData sends only files under data/.";
    }
    default:
      return `During play, ${tool} is off: it could reach secret or sealed canon.`;
  }
}

if (existsSync(join(root, "data", ".playing"))) {
  try {
    const reason = verdict(JSON.parse(readFileSync(0, "utf8")));
    if (reason) deny(reason);
  } catch (err) {
    deny(`The play guard could not read this call (${err && err.message}), so it is refused.`);
  }
}
