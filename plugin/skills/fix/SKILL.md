---
name: fix
description: Use when the user asks to fix codebase rule violations that TVA reports, for all rules or one rule.
argument-hint: "[rule] [how to fix it]"
---

# Fix violations

`/tva:fix` fixes all rules. `/tva:fix <rule>` fixes one. `/tva:fix <rule> "<how>"`
fixes one with the user's instructions. A user can name a rule by title or id.

Never edit `.tva/`, and never add `tva-ignore` to make a count go down.

## The loop

1. `tva lint --format json` lists **all** violations. Note the count of every rule.
2. Group by rule, never by file: one rule is one reviewable commit. Order:
   `critical` to `low`, and the `local` lane before the `refactor` lane (the lane
   is in `.tva/rules.json`).
3. For each rule group:
   - `local`: make the smallest safe edit. Where no correct fix exists, leave the
     line and say why.
   - `refactor` (code moves between files): show the plan and **wait for
     approval**. Make sure a test covers the code that moves. If there is none,
     write it first. Then move the code.
4. **Verify** with `tva lint --format json`: this rule is at 0 (or only the lines
   you left on purpose), and **no other rule's count is higher** than before. If
   one is, fix that before you continue. A line with two bad values counts once,
   so read each line that is still reported.
5. Run the project's tests. Commit this rule group alone.

## Report

For each rule: the count before and after, what you left and why, and anything
that you could not verify (for example a visual change that you did not look at).
`tva lint` exits 1 while any rule has hits: judge by the counts.
