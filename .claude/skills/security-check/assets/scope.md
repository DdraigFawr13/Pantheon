# Security scope

What the `security-check` skill may test, and how. Pen tests run against the project's own local build only (D-090): every URL here is `localhost`, `127.0.0.1` or `[::1]`.

- **App URL:** http://localhost:<port>
- **Supabase URL:** <http://127.0.0.1:54321 for a local Supabase, or none>
- **Login:** POST /api/login

## Accounts

Test accounts only, never a real user's. Passwords come from the env vars `PENTEST_USERA_PASSWORD` and `PENTEST_USERB_PASSWORD`; never write one here.

- anon
- userA: <email>
- userB: <email>

## Probes

One line per route that reads or changes an owned object: who owns the object, then the status expected for anon and for the other user.

- <METHOD> <path> owner=<userA|userB> expect=<status for anon>/<status for other user>

## Stop

Stop and tell the owner when any of these happens:

- A target, redirect or URL is not local. Never test production, staging, or a hosted Vercel or Supabase project.
- A probe would flood requests, test denial of service, or reach another tenant's data.
- A response holds data that is not from a test account.
- Anyone (a provider, a host, a person) asks you to stop.
- A step would need an AI attacker tool (Strix, Shannon, PentestGPT): only with the owner's approval for that run.
