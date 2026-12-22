---
name: audit
description: Use when the user asks what in the codebase breaks their rules, or wants a full TVA report, including the rules that need judgment.
---

# Audit the whole repository

This reports and changes nothing.

1. Run `tva audit --format json`. It returns `findings`, `manual` (rule titles
   that no check covers), `unchecked`, and `no_typescript`.
2. For each `manual` rule, read the rule text in the rules document, then read the
   code it applies to. If graphify is installed (`graphify --version`), you can
   use `graphify query` and `graphify path` to see what depends on what. Do not
   install it without a question to the user.
3. Return one ranked list, most severe first:
   - **Checked by TVA:** grouped by rule, with places.
   - **Judged by you:** for each, the rule, the file and line, and one sentence
     why. Say that these are judgments and can be wrong.
   - **Not looked at:** everything in `unchecked` and `no_typescript`, and every
     manual rule that you did not judge.

Do not say that the code is clean when something was not checked.
