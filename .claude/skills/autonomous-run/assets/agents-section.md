## Autonomous runs

Approved by Morgan in <PR link>. Used by the `autonomous-run` skill.

- Cap: 3 slices or 8 hours
- Allowed: Bash(npm run check)
- Allowed: Bash(npm test)

GIT-07, GIT-08 override: in an autonomous run, a slice thread marks its PR ready and never merges or turns on auto-merge; the run's coordinator merges after its reviewer.
