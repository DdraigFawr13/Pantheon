// First-deploy guard (SAFE-01; docs/specs/security.md J1, J2; D-093 Q2): in a repo with an explicit
// deploy signal, deny deploy commands, deploy MCP tools and pushes or merges to the default branch
// until docs/security/first-deploy.md is approved. A repo with no signal is never blocked. This stops a
// session that forgets the check, not one that forges the record (spec Risks).
// Also pentest.scope (J5, D-090 default 7): in every repo, deny a scanner aimed at a host that is not local.
// Synced from AI-Master-Instructions (hook/guards); edit it there.
import fs from 'node:fs';
import path from 'node:path';
import { gitSubcommand, hasFlag, operands } from '../parse.mjs';
import { parsePush } from './git.mjs';

export const RECORD = 'docs/security/first-deploy.md';
export const MESSAGE = "first public deploy: run the `security-check` skill and get the owner's approval";
/** Deploy and merge MCP tools, matched by the name after the server id. The hook matcher in catalog.json lists the same. */
export const DEPLOY_TOOLS = ['merge_pull_request', 'create_deployment', 'request_promote', 'promote_deployment', 'assign_alias', 'start_rolling_release', 'deploy_edge_function', 'apply_migration', 'merge_branch'];
const TOOL_RE = new RegExp(`^mcp__.+__(${DEPLOY_TOOLS.join('|')})$`);

const STATUS_RE = /^- \*\*Status:\*\* (Approved|Not deployed)\s*$/m;
const BY_RE = /^- \*\*Approved by:\*\* https:\/\/claude\.ai\/artifact\/[A-Za-z0-9]+\s*$/m;

/** Whether <root>'s record approves deploys: both lines present. A missing or unreadable record does not. */
export function approved(root) {
  let text;
  try {
    text = fs.readFileSync(path.join(root, RECORD), 'utf8');
  } catch {
    return false;
  }
  return STATUS_RE.test(text) && BY_RE.test(text);
}

const GH_API_VALUED = new Set(['-X', '--method', '-f', '-F', '--field', '--raw-field', '-H', '--header', '--input', '-q', '--jq', '-t', '--template', '--hostname', '--cache', '-p', '--preview']);
const GH_VALUED = new Set(['-R', '--repo', '-r', '--ref', '-f', '-F', '--field', '--raw-field']);

/** `npx vercel --prod` → { name: 'vercel', args: ['--prod'] }; other commands unchanged. */
function unwrap({ name, args }) {
  let rest = null;
  if (name === 'npx' || name === 'bunx') rest = args;
  else if ((name === 'pnpm' || name === 'yarn') && args[0] === 'dlx') rest = args.slice(1);
  if (!rest) return { name: path.basename(name ?? ''), args };
  const i = rest.findIndex((a) => !a.startsWith('-'));
  if (i < 0) return { name: '', args: [] };
  return { name: path.basename(rest[i]).replace(/(.)@[^/]*$/, '$1'), args: rest.slice(i + 1) };
}

/** The HTTP method a `gh api` call uses: -X or --method, else POST with fields, else GET. */
function ghMethod(args) {
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '-X' || a === '--method') return String(args[i + 1] ?? '').toUpperCase();
    const m = /^(?:-X|--method=)(.+)$/.exec(a);
    if (m) return m[1].toUpperCase();
  }
  return hasFlag(args, null, '-f', '-F', '--field', '--raw-field', '--input') ? 'POST' : 'GET';
}

const SCRIPT_RUNNERS = new Set(['npm', 'pnpm', 'bun']);

/** A short label when the simple command is a deploy, a push to `branch` or a PR merge; else null. */
function deployCommand(c, facts) {
  const { name, args } = unwrap(c);
  const ops = operands(args);
  if (name === 'vercel') return hasFlag(args, null, '--prod') || ops[0] === 'promote' ? 'vercel' : null;
  if (name === 'netlify') return ops[0] === 'deploy' && hasFlag(args, null, '--prod') ? 'netlify deploy --prod' : null;
  if (name === 'supabase') {
    if (ops[0] === 'db' && ops[1] === 'push') return 'supabase db push';
    return ops[0] === 'functions' && ops[1] === 'deploy' ? 'supabase functions deploy' : null;
  }
  if (SCRIPT_RUNNERS.has(name) || name === 'yarn') {
    const script = ops[0] === 'run' || ops[0] === 'run-script' ? ops[1] : name === 'yarn' ? ops[0] : null;
    return script && script.startsWith('deploy') ? `${name} run ${script}` : null;
  }
  if (name === 'gh') {
    const [sub, ...rest] = args;
    if (sub === 'workflow') {
      const w = operands(rest, GH_VALUED);
      return w[0] === 'run' && /deploy/i.test(w[1] ?? '') ? 'gh workflow run' : null;
    }
    if (sub === 'api') {
      const [route = ''] = operands(rest, GH_API_VALUED);
      if (!/pulls\/\d+\/(merge|ccr\/auto_merge)$/.test(route.replace(/\/+$/, ''))) return null;
      return ['GET', 'DELETE'].includes(ghMethod(rest)) ? null : 'gh api merge';
    }
    return null;
  }
  if (name === 'git') return pushToDefault(c, facts);
  return null;
}

/** 'git push' when the push targets the default branch; null otherwise, or with no remote base. */
function pushToDefault(c, facts) {
  const { sub, rest } = gitSubcommand(c.args);
  if (sub !== 'push') return null;
  const base = facts.base;
  if (!base) return null;
  const branch = base.replace(/^[^/]+\//, '');
  if (hasFlag(rest, null, '--all', '--mirror')) return 'git push';
  const current = () => facts.git(['symbolic-ref', '--short', '-q', 'HEAD'], c.dir);
  const { refspecs } = parsePush(rest);
  if (!refspecs.length) return current() === branch ? 'git push' : null;
  for (const r of refspecs) {
    const spec = r.replace(/^\+/, '');
    let dst = spec.includes(':') ? spec.slice(spec.indexOf(':') + 1) : spec;
    if (dst === 'HEAD') dst = current();
    if (dst && dst.replace(/^refs\/heads\//, '') === branch) return 'git push';
  }
  return null;
}

export const PENTEST_MESSAGE = 'pen tests run against local builds only (D-090)';
const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '[::1]']);

/**
 * Whether a URL's host is localhost, 127.0.0.1 or [::1], read with `new URL()` (http or https, any port,
 * no user info). The host must also be spelled that way in the text: `new URL()` turns 2130706433,
 * 0x7f.1 and [0:0:0:0:0:0:0:1] into loopback, but scanners don't all read those the same way.
 * pentest-probes.mjs in the security-check skill keeps the same function; a test keeps them in step.
 */
export function isLocalUrl(text) {
  if (typeof text !== 'string') return false;
  let u;
  try {
    u = new URL(text);
  } catch {
    return false;
  }
  if ((u.protocol !== 'http:' && u.protocol !== 'https:') || !LOCAL_HOSTS.has(u.hostname)) return false;
  // The host as written, port cut; user info (`evil.com@localhost`) or another spelling makes it differ.
  const m = /^[a-z][a-z0-9+.-]*:\/\/([^/?#\\]*)/i.exec(text.trim());
  return Boolean(m) && m[1].toLowerCase().replace(/:\d*$/, '') === u.hostname;
}

const URL_SHAPED = /^[a-z][a-z0-9+.-]*:[\\/]{2}/i;
/** A bare host argument (nmap): only the three local names, with an optional port; no ranges or CIDR. */
const LOCAL_BARE = /^(?:(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?|::1)$/i;
const localBare = (v) => (URL_SHAPED.test(v) ? isLocalUrl(v) : LOCAL_BARE.test(v));
/** A target flag's value: a URL, or a host with an optional port and path (`localhost:4173/x`). */
const localTarget = (v) => (URL_SHAPED.test(v) ? isLocalUrl(v) : isLocalUrl(`http://${v}`));

/** Per scanner: flags whose value is a target, and flags that read targets from a file or pick them. */
const SCANNERS = {
  'zap-baseline.py': { target: ['-t'] },
  'zap-full-scan.py': { target: ['-t'] },
  'zap-api-scan.py': { target: ['-t'] },
  'zap.sh': { target: ['-quickurl'] },
  nuclei: { target: ['-u', '--u', '-target', '--target'], list: ['-l', '--l', '-list', '--list'] },
  nikto: { target: ['-h', '--h', '-host', '--host'] },
  sqlmap: { target: ['-u', '--url'], list: ['-m', '-r', '-l', '-g', '-x'] },
  ffuf: { target: ['-u'], list: ['-request'] },
  nmap: {
    host: ['-sI', '-b'],
    list: ['-iL', '-iR'],
    // nmap's options that take a value, so their values are not read as targets.
    valued: ['-p', '-e', '-S', '-D', '-g', '-oN', '-oX', '-oS', '-oG', '-oA', '-T', '--exclude', '--excludefile', '--script', '--script-args', '--script-args-file', '--top-ports', '--port-ratio', '--max-retries', '--host-timeout', '--scan-delay', '--max-scan-delay', '--min-rate', '--max-rate', '--source-port', '--data', '--data-string', '--data-length', '--ttl', '--mtu', '--spoof-mac', '--dns-servers', '--proxies', '--max-parallelism', '--min-parallelism', '--min-hostgroup', '--max-hostgroup', '--min-rtt-timeout', '--max-rtt-timeout', '--initial-rtt-timeout', '--version-intensity', '--stylesheet', '--datadir', '--servicedb', '--versiondb', '--resume'],
  },
};

/** Why a scanner's arguments reach past the local host (the first target that is not local); null when every target is local or none is named. */
function offTarget(name, args) {
  const spec = SCANNERS[name];
  const flagOf = (a) => (a.startsWith('-') && a.includes('=') ? a.slice(0, a.indexOf('=')) : a);
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    const flag = flagOf(a);
    const inline = flag !== a ? a.slice(flag.length + 1) : null;
    const value = inline ?? args[i + 1];
    // Any word that is a URL, or a --flag=URL, is checked whatever the flag.
    const word = inline ?? a;
    if (URL_SHAPED.test(word) && !isLocalUrl(word)) return `${word} is not local`;
    if (spec.list?.includes(flag)) return `${flag} reads targets from a file or a search, which can't be checked`;
    if (spec.target?.includes(flag) && value !== undefined) {
      if (!localTarget(value)) return `${value} is not local`;
      if (inline === null) i += 1;
      continue;
    }
    if (spec.host?.includes(flag) && value !== undefined) {
      if (!localBare(value)) return `${value} is not local`;
      if (inline === null) i += 1;
      continue;
    }
    if (name !== 'nmap') continue;
    if (spec.valued.includes(flag)) {
      if (inline === null) i += 1;
      continue;
    }
    if (a === '--') {
      const bad = args.slice(i + 1).find((v) => !localBare(v));
      return bad ? `${bad} is not local` : null;
    }
    if (!a.startsWith('-') && !localBare(a)) return `${a} is not local`;
  }
  return null;
}

/** For a simple command that runs a scanner (directly, via python, npx or `docker run`), why it reaches past the local host; else null. */
function scannerTarget(c) {
  let { name, args } = unwrap(c);
  if (/^python[0-9.]*$/.test(name)) {
    const [script, ...rest] = operands(args);
    if (!script) return null;
    name = path.basename(script);
    args = rest;
  }
  if (name === 'docker' || name === 'podman') {
    if (operands(args)[0] !== 'run') return null;
    const j = args.findIndex((a) => SCANNERS[path.basename(a)]);
    if (j >= 0) {
      const hit = offTarget(path.basename(args[j]), args.slice(j + 1));
      if (hit) return hit;
    }
    const url = args.some((a) => a.includes('zaproxy')) && args.find((a) => URL_SHAPED.test(a) && !isLocalUrl(a));
    return url ? `${url} is not local` : null;
    return null;
  }
  return SCANNERS[name] ? offTarget(name, args) : null;
}

export const checks = [
  {
    id: 'deploy.first',
    rule: 'SAFE-01',
    mode: 'deny',
    events: ['PreToolUse'],
    // No `tools`: the runtime matches tool names exactly, and this check covers Bash plus any server's deploy tools.
    test(input, facts) {
      const tool = input?.tool_name;
      let hit = null;
      if (tool === 'Bash') {
        for (const c of facts.commands()) {
          hit = deployCommand(c, facts);
          if (hit) break;
        }
      } else if (typeof tool === 'string' && TOOL_RE.test(tool)) hit = tool;
      if (!hit || !facts.deployable || approved(facts.root)) return null;
      return MESSAGE;
    },
  },
  {
    id: 'pentest.scope',
    rule: 'SAFE-01',
    mode: 'deny',
    events: ['PreToolUse'],
    tools: ['Bash'],
    // Every repo, deployable or not: pen tests run against the project's own local build only (D-090).
    test(input, facts) {
      for (const c of facts.commands()) {
        const hit = scannerTarget(c);
        if (hit) return `${PENTEST_MESSAGE}: ${hit}; scan localhost, 127.0.0.1 or [::1]`;
      }
      return null;
    },
  },
];
