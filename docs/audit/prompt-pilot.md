# Build 7 · Is it worth moving one narrator rule?

**Keep the current prompt.** Beast bonding accounts for about 151 of the 24,377 estimated tokens in the cacheable system block, or 0.62%. The saving applies only when the character has no access to a bond, no pending offer and no bonded animal. A live cost comparison is still open.

## What changed in the experiment

The pilot separates the beast instructions from the ally combat rule in the same paragraph. The ally rule stays available to human companions. The engine decides who is eligible, so the first offer gets the instructions before a beast exists. Existing bonds and pending offers also qualify independently. A rescue can have no beast entry in the usual due list.

| Layout | Ordinary character | Eligible, pending or bonded character | Cache consequence |
|---|---|---|---|
| Current | All rules | All rules | One stable system prefix |
| Split | Omit the card | Put the card after the cache boundary | One shorter prefix. About 151 more uncached tokens per call when active |
| Inline | Omit the card | Preserve the complete original prompt | Two prefixes. A change of eligibility may require another cache write |

The figures use the engine's character-count estimate. They cover the changed system blocks only. They cannot establish a bill, cache hit rate or time saving. A four-call turn with the split card active moves about 604 estimated tokens outside the cache boundary.

## Evidence

The offline run covered 11 disposable states at each saved violence setting. Tests checked Hybrid, authority, the shared ally rule, and the live violence line. Pending offers and active combat were inspected without sending a move. Nine other states ran through the full turn loop under all three layouts, with 32 scripted calls per layout.

- All three produced the same histories sent to the model, tool definitions, events, final state, random stream, narration and rejection log for the supplied replies.
- First offers succeeded through class, affinity, Oath and Talent eligibility. The waiting, bonded, rescue and recently refused cases received the instructions. The ordinary case omitted the card.
- One deliberately empty reply per layout triggered one rejection and a successful retry. No fallback occurred.

The replies were scripted. This demonstrates prompt routing and engine parity. It does not measure how often a model misses a rule, invents a bond, speaks for the player or forgets a missing animal.

## Reproduce and decide

From the checkout, run `.venv/bin/python -m scripts.prompt_pilot`. It uses no campaign, writes no save and makes no provider calls.

The optional `--live` mode requires the configured Anthropic narrator and credentials and incurs API charges. It accepts one synthetic case per invocation from `ordinary`, `first`, `waiting`, `rescue` and `refused`. Each invocation runs the two distinct prompts. For any fixed state the inline version equals one of them. Use `--reverse` to counterbalance order. Compare cold and repeated requests separately, including an eligibility transition. Keep the same model and settings. A missing counter is unknown.

The meter separates input, cache writes, cache reads and output per call. It also records prose retries, rejected or dropped actions, invalid offers, previews and fallbacks. It prints no prompt or prose. Review voluntary offers in a separate private playtest. A quiet opportunity can pass without an offer. An animal that is waiting cannot act beside the player, and a pending bond or name must remain the player's decision.

No model or key was configured during this run. Actual usage, cache reuse, spontaneous rule misses and live retry rates remain unmeasured. Keep the existing prompt unless matched live comparisons show a saving without lost guidance or more retries.
