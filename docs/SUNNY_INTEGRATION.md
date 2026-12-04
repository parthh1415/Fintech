# Sunny integration handoff

Sunny's changes preserve the API and the agreed production defaults. Keep the stand-in objective while validation imports it. Estimation/validation compatibility modules forward old imports to the maintained implementations.

## Combining with audit-engine PR #2

Tested against Aha commit `e93a1eb692aad217caed3915b23d6b986ac7a985` and main `af84179a2109fa981ea4aff8583bb149837cd7c8` in a temporary combined tree. Parth owns the actual merge.

- In `engine.py`, retain Aha's audit/objective imports and Sunny's estimation/validation imports. Set `ENGINE_SOURCE` only when integration is complete.
- Retain Sunny's independent source-reading calculation in `test_net_benefit_by_hand` and explicit arithmetic/geometric monkeypatches in `test_geometric_assumptions_get_converted`, alongside Aha's added tests.
- In Aha's `test_hurtful_full_change_can_overshoot_a_helpful_smaller_step`, replace `a = Assumptions()` with `a = Assumptions(risk_aversion=4)`. The new cited inputs make the default case neutral, so it no longer exercises the intended overshoot. With explicit risk aversion 4, the full move hurts and a 35% step helps; the test still verifies the stronger verdict/action/explanation assertions. This changes only a test scenario, not production defaults.
- Validation and the evaluation script can import the promoted `objective` after that module is merged. Aha's audit can then import the top-level estimation directly. Keep shims until all consumers are migrated.
- Regenerate samples after the combined merge; Sunny already regenerated them for the cited inputs on the current engine. Do not retain old placeholder demo numbers in the deck.

The combined suite initially had 148 passing tests and this one source-sensitive failure. After the explicit-risk fixture correction, **all 149 tests passed** (19.91 seconds). The correction is a tested integration proposal; it has not been pushed onto Aha's branch.

User testing remains pending actual participants. `USER_TESTING.md` supplies the protocol, not completed results.
