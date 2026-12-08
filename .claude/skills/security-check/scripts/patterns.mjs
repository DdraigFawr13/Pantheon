// Key patterns by name: a copy of KEY_PATTERNS in .claude/hooks/guards/checks/secrets.mjs, kept here because a synced
// project's skill and hook folders sit apart (and Rapid may drop either). tests/security-check/scan.test.mjs fails if they differ.
export const KEY_PATTERNS = [
  ['aws-key', /AKIA[0-9A-Z]{16}/],
  ['private-key', /-----BEGIN [A-Z ]*PRIVATE KEY-----/],
  ['github-token', /gh[pousr]_[A-Za-z0-9]{36}/],
  ['github-token', /github_pat_[A-Za-z0-9_]{22,}/],
  ['anthropic-key', /sk-ant-[A-Za-z0-9_-]{20,}/],
  ['slack-token', /xox[baprs]-[A-Za-z0-9-]{10,}/],
];
