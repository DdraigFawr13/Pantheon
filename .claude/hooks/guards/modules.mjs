// The PreToolUse and PostToolUse check modules, as paths relative to this file. The entry points run them;
// Synced from AI-Master-Instructions (hook/guards); edit it there.
export const PRE_TOOL_USE = ['./checks/shell.mjs', './checks/secrets.mjs', './checks/git.mjs', './checks/synced.mjs', './checks/tests.mjs', './checks/ci.mjs', './checks/edits.mjs', './checks/design.mjs', './checks/coord.mjs', './checks/deploy.mjs', './checks/forms.mjs'];
/** The safety floor the PC hook runs in repos without project guards (D-095); it skips deploy.first (A4). */
export const FLOOR_PRE_TOOL_USE = ['./checks/secrets.mjs', './checks/git.mjs', './checks/tests.mjs', './checks/deploy.mjs'];
export const POST_TOOL_USE = ['./checks/edits.mjs'];

export const urls = (list) => list.map((p) => new URL(p, import.meta.url).href);
