# Security audit

Covers what a public deploy exposes: keys, database access rules, auth, owner checks, output encoding, dependencies, configuration, prompts fed outside text, and data records.
Use it at the end of a plan phase with the other kinds, and as step 3 of the `security-check` skill before a first public deploy.

Readers can't run commands: the main session runs `node .claude/skills/security-check/scripts/scan.mjs` and puts its table in each brief. Name every finding's checklist id (`SEC-<n>`) in its title. A finding blocks a deploy only with a reproduction: a command and its output, or a failing test (VER-05).

Sources in brackets: rule ids are the shared rules (SUPA ids from the Supabase stack); A01-A03 are the OWASP Top 10:2025; the spec is `docs/specs/security.md` in AI-Master-Instructions.

1. **SEC-1** Flag key, token or secret literals in client code, and any secret under a public build prefix (`VITE_`, `NEXT_PUBLIC_`, `PUBLIC_`), which the bundle ships to every visitor; take hits from the scan table too. Name protected files by path only. [SAFE-02; CWE-798]
2. **SEC-2** Flag a Supabase service-role or secret key anywhere but server functions and CI secrets: client code, `.env.example`, docs or tests. The anon or publishable key is public by design. [SUPA-04]
3. **SEC-3** Flag every table without row level security enabled, and every insert, update or delete policy that allows any row (`with check (true)`, `using (true)`). [SUPA-03; CWE-284]
4. **SEC-4** Flag a route, server function or API handler that reads or changes data with no check for a signed-in user. [A01 Broken Access Control; CWE-306]
5. **SEC-5** Flag a handler that loads an object by an id from the request without checking that the signed-in user owns it or may see it (IDOR). [A01 Broken Access Control; CWE-639]
6. **SEC-6** Flag user text written into HTML unencoded (`innerHTML`, `dangerouslySetInnerHTML`, `v-html`, template strings into markup), and a page with no Content-Security-Policy. [CWE-79]
7. **SEC-7** Flag runtime dependencies with a known advisory, from the scan's npm audit, osv-scanner or lockfile rows; name the package, version and advisory id. [A03 Software Supply Chain Failures]
8. **SEC-8** Flag misconfiguration: CORS `*` with credentials, debug or admin routes left on, default passwords, permissive storage buckets, missing security headers. [A02 Security Misconfiguration]
9. **SEC-9** Flag outside text (a fetched page, an upload, an issue, an email) placed in a model's prompt, above all its system prompt, when that model can also reach private data or send data out (an email, a web request, a write tool): the lethal trifecta. [SAFE-06; CWE-1427]
10. **SEC-10** Flag a data file or data feed with no row in `docs/DATA-SOURCES.md` (or the `## Data sources` section of a Rapid NOTES.md) giving its source, licence, caching and AI-use terms. [SAFE-05]
