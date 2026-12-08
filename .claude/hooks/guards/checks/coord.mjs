// Coordinator guard (D-092), run by the PreToolUse hook: coord.brief denies a create_session brief
// that doesn't ask the child to send_message "@parent", since a cleanly finished child doesn't
// notify its parent. coord.record (edits.mjs) notes allowed calls; gate.coord (gates.mjs) reads them.
// Synced from AI-Master-Instructions (hook/guards); edit it there.

export const CREATE_SESSION = 'mcp__claude-code-remote__create_session';

/** Whether a brief asks the child to report back: it names both `send_message` and `@parent`. */
export function briefOk(prompt) {
  return typeof prompt === 'string' && prompt.includes('send_message') && prompt.includes('@parent');
}

export const checks = [
  {
    id: 'coord.brief',
    rule: 'DEL-04',
    mode: 'deny',
    events: ['PreToolUse'],
    tools: [CREATE_SESSION],
    test(input) {
      if (briefOk(input?.tool_input?.prompt)) return null;
      return 'a session brief must tell the child to send_message "@parent" when merged or blocked, with the release text in a code block (the `ledger` skill report-back line, D-027, D-092); add that line and retry';
    },
  },
];
