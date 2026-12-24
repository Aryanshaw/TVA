---
name: init
description: Use when the user wants to set up TVA in a repository, or to turn a written rules document (CODEBASE_RULES.md, CLAUDE.md, CONTRIBUTING.md) into checks, or to update those checks after the rules changed.
---

# Compile a prose rules document into `.tva/rules.json`

Your output is judged on two numbers: how many honest mistakes it **catches**,
and how many of its hits are **right**. A warning on correct code teaches the
agent to ignore every warning, and a clause with no check is never enforced.
When a check is likely right but not certain, give it `medium` or `low` severity:
it is reported and blocks nothing. Use `manual` only when no text or code shape
shows the mistake.

First check that `tva --help` works. If it does not, tell the user to run
`curl -fsSL https://raw.githubusercontent.com/Aryanshaw/TVA/main/install.sh | sh` and stop.

## 1. Find the rules

Use the document the user names. Otherwise look for `CODEBASE_RULES.md`,
`CONTRIBUTING.md`, `CLAUDE.md`, `AGENTS.md`. Also read the project's lint
configuration and any test that enforces a rule: they often name the exact list
that the prose leaves vague.

**If none of them states codebase rules, draft `CODEBASE_RULES.md` first.** Follow
[rules-template.md](rules-template.md), in the folder of this skill, then compile
the file that the user confirmed.

Skip a rule that the compiler or the linter already fails on, and say which tool
covers it.

**Split the document into clauses first.** A clause is each sentence, bullet, or
table cell that says never, must, only, no, always, or what a file holds. One
heading often has five. Each clause gets its own check, or a `manual` entry that
names it. A heading with one check is not done.

**Audit the whole repository.** A section about a folder covers all of it,
scripts too. Rules for application code (data access, transactions, model names,
layers) skip test files, unless the user says that they apply. Also skip code
that the document says nobody edits by hand. Narrow a `scope` for no other
reason than an exception that the document or the user gives.

**Ask which folders are shared** before you write a feature-boundary rule. The
document often names only some of them. Exclude them and allow them as targets.
If the user says that the whole repository is shared code, write no
feature-boundary rule, and tell them which clause of the document that turns off.

## 2. Compile each rule: all six steps, in this order

1. **Read the whole rule and its sources.** Every exception becomes an `exclude`,
   an `allow`, or a narrower pattern. Every named list goes into the check as is.
2. **Write examples first**, from the rule text only: at least three `bad` samples
   in different forms and two `good` samples, one for each exception. A `bad`
   sample is what a person writes by honest mistake: other variable names, other
   import styles, several lines.
3. **Write the check**, then run `tva test` until every example passes. If it
   cannot pass, the rule is `manual`.
4. **Review the first hits.** Run `tva lint --format json` and read up to 20 hits
   of the rule. For each wrong one, add it to `good`, tighten the check, and run
   `tva test` again.
5. **Check the idea, not the example.** The document's example is one form of the
   mistake. List the others: every API that does the same thing (the project's
   own wrappers and clients too: search the imports for them), other names for the
   same value or state, the value written inline or held in a constant. Add at
   least one `bad` sample that the document does not show.
6. **Ask the user** when a rule has an unclear list, when the code and the rule
   disagree, or when a rule has more than 15 hits. Ask what they meant. Do not
   guess.

## The file

```json
{
  "version": 1,
  "python_roots": ["api"],
  "rules": [
    {
      "id": "B2", "kind": "forbid_pattern",
      "title": "Database queries outside crud.py",
      "severity": "high", "lane": "refactor",
      "scope": ["api/app/**"], "exclude": ["api/app/**/crud.py"],
      "pattern": "\\bsession\\.(?:get|execute|add)\\(",
      "message": "All database access goes in crud.py.",
      "examples": {
        "bad": [{"files": {"api/app/a/handlers.py": "row = await session.get(Job, i)\n"}}],
        "good": [{"files": {"api/app/a/handlers.py": "await session.commit()\n"}}]
      }
    },
    {"id": "C6", "kind": "manual", "title": "Plain words", "why": "judgment"}
  ]
}
```

- `python_roots`: the folders that Python imports start from, `"."` for the
  repository root (the default). Look at how modules import each other.
- Every checked rule needs `id`, `kind`, `title`, `severity`, `scope`, `message`,
  and the fields of its kind. `exclude`, `lane`, and `examples` are optional, but
  write `examples`. A `manual` rule needs `id`, `kind`, `title`, `why`.
- `scope`, `exclude`, `targets`, `allow`, `allowed`, `names_from` are lists of
  **file globs** (`names_from` is one glob), not module names: `app/**`, not `app.*`.
- `title` is plain English. People see it. The `id` stays short.
- `severity`: `critical`, `high`, `medium`, `low`. Hooks block on `critical` and
  `high` only. Style rules are `medium` or `low`.
- `lane`: `local` (safe edit) or `refactor` (moves code).
- Globs: `*` stays in one folder, `**` crosses folders, `{a,b}` is a choice.
- `.tva/` is never checked.

## Kinds (closed set: never invent one)

| Kind | Extra fields | Use it for |
|---|---|---|
| `forbid_pattern` | `pattern` | text that must not appear |
| `require_pattern` | `pattern` | text that every file in scope has |
| `path_must_match` | `allowed`, `names_from` | where files live, banned file names (`allowed: []`) |
| `forbid_import` | `targets`, `allow`, `group` | layers and feature boundaries |
| `require_base` | `bases`, `classes` | classes that must inherit |
| `forbid_call` | `calls` | banned calls (`asyncio.create_task`, `*.record_exception`) |
| `require_with_call` | `call`, and `inside: "try"` or `also_calls` | a call that needs its safety step |
| `require_doc` | `needs` (`comment`, `docstring`) | comments above definitions |
| `manual` | `why` | judgment, process, anything else |

- `calls`, `call`, and `also_calls` are matched with `*` wildcards against the
  whole callee as it is written: `session.get` does not match
  `self.session.get`, and `*.commit` does not match a bare `commit()`. Give both
  forms (`["commit", "*.commit"]`) in `calls`. `call` is one string: write two
  rules when you need two forms.
- Examples of an import or class rule must contain the imported files too.
  Without them nothing resolves, and a `good` example proves nothing:
  `{"files": {"a/x.py": "import b.y\n", "b/y.py": ""}}`.
- Patterns are Python regular expressions. `code_only` (default true) removes
  comments and Python docstrings first. Strings stay.
- `diff_only: true` checks only what a change adds. Use it for rules about what
  code should contain. `require_doc` has it by default.
- `group` is a glob with one `*`, such as `src/features/*`. An import is forbidden
  only between two different groups. One rule then covers every feature, also new
  ones.
- `names_from` is a glob of folders or files. Their names are the values that
  `{name}` accepts, as in `"allowed": ["tools/{name}/*.py"]`.
- Parser kinds (`forbid_import`, `require_base`, `forbid_call`,
  `require_with_call`, `require_doc`) work for Python, TypeScript, and
  JavaScript. For another language, the rule is `manual`.
- Prefer a parser kind to a pattern when both can express the rule: comments and
  strings never match a parser kind.

## Guidelines, each from a measured failure

1. **Match the value, not the container.** A ban on `style={{` also flags
   `style={{ width }}`. Ban a color inside the style.
2. **A rule that names a pattern** ("class-based", "factory") is split into the
   marks that pattern leaves: the shape that must be present and the shortcut
   that must be absent. In the report, say that this finds the obvious violation
   and does not prove good design. If there is no mark, the rule is `manual`.
3. **Does the check flag the language's normal form?** `_, err := f()` in Go and
   `except Exception:` in Python are often correct.
4. **"This file holds only X"** bans what else could appear there: a top-level
   function in a file of shapes or types is a `forbid_pattern` on that file name.
5. **"Every X site also does Y"** is `require_with_call` with `also_calls`.
6. **An exception that a comment grants** ("say why, right there") still gets a
   check. The `message` tells the writer to add `tva-ignore: <rule id>` and the reason.
7. **The exception is often a few lines later.** "All database access is in
   `crud.py`" and "`crud.py` never commits" together mean that `commit()` outside
   `crud.py` is correct.

Commit the `.tva/` folder: CI and teammates read it. If `git check-ignore .tva/rules.json`
prints it, add `!.tva/` to `.gitignore` and say so.

## A second run merges

If `.tva/rules.json` exists, match rules by `id`. Add new ones. Do not change or
remove an existing rule without a question to the user: hand edits hold the
accuracy.

## Report

- How many rules are checked and how many are `manual`, with the reason for each.
- Every question from step 5.
- What each split rule does not cover.

## 3. Set up the agent pointer, hooks and CI

Ask the user before you write these files.

**Agent pointer.** TVA tells an agent about a rule only after the agent breaks it.
So that agents follow the rules from the start, add this line to the project's
`CLAUDE.md` and `AGENTS.md`, whichever exist (create `CLAUDE.md` if neither does),
with the path of the rules document:

```markdown
Before you write or change code, read `CODEBASE_RULES.md` and follow it.
```

A file that is the rules document, or already points to it, needs no line.

**Git hooks.** Find the hook folder with `git rev-parse --git-path hooks` (it
respects `core.hooksPath`). Make each file executable. If a hook exists, add to it
and keep what it does.

`pre-commit`:

```sh
#!/bin/sh
if command -v tva >/dev/null 2>&1; then
  tva lint --staged --fail-on high || exit $?
else
  echo "tva is not installed: nothing was checked" >&2
fi
```

`pre-push` (git sends the refs on standard input; if the existing hook reads it,
save it with `input=$(cat)` and give it to both):

```sh
#!/bin/sh
if command -v tva >/dev/null 2>&1; then
  tva lint --push --fail-on high || exit $?
else
  echo "tva is not installed: nothing was checked" >&2
fi
```

On the first commit or the first push of a branch with nothing to compare with,
`tva` reports the violations and blocks nothing. That is expected.

**CI.** For GitHub, copy `tva-ci.yml` from the folder of this skill to
`.github/workflows/tva.yml`. Set the default branch and the step that installs the
project's packages. For another CI system, show the commands. Then tell the user
to make the check **required** in the repository settings: without that, a failed
check does not stop a merge. Do not change repository settings yourself.
