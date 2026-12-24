# TVA

**The <s>C</s>ode Variance Authority**: your codebase rules, enforced on the change.

**[aryanshaw.github.io/TVA](https://aryanshaw.github.io/TVA/)**

> **Status: v1 is built and tested, and not yet on PyPI.** Its accuracy on a
> repository that nobody tuned it on is not measured yet.

You wrote your codebase rules down. Coding agents forget them. TVA turns that
document into checks and runs them where nobody can forget: at commit, at push,
in CI, and while the agent works. It reports only what a change **adds**.

`ruff` and `eslint` know your language. TVA knows your conventions. It ships zero
rules and reads yours.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/Aryanshaw/TVA/main/install.sh | sh
```

This installs the `tva` command with `uv` or `pipx`, and the Claude Code plugin if
`claude` is on your machine. Then run `/tva:init` in your project. To install the
command only, from a copy of this repository: `pip install .`

Python 3.9 or later, no dependencies. Import, class, call, and doc rules for
TypeScript also need `node` and the project's `typescript` package.

## Use

```bash
tva lint --staged      # what you are about to commit
tva lint --since main  # what your branch adds
tva audit              # everything in the repository
tva test               # does every rule pass its own examples?
```

```
src/a.py:2:1: high Database queries outside crud.py [B2]
1 variant detected.
```

Exit `0`: nothing to block. `1`: blocked. `2`: TVA could not check, and says why.

The rules live in `.tva/rules.json`. In Claude Code, the plugin in [`plugin/`](plugin)
adds `/tva:init` (compile your rules document, or draft one from your code, point
your agents to it, set up git hooks and CI),
`/tva:audit`, `/tva:fix`, and hooks that warn the agent while it edits.

## What it checks

| Rule | Example |
|---|---|
| Text that must or must not appear | no hardcoded colors |
| Where files live, banned file names | tools sit in `tools/<agent>/` |
| What imports what | a feature uses only the public file of another |
| Classes that must inherit | agents inherit your output validator |
| Calls: banned, or without their safety step | `commit()` outside `try` |
| Comments and docstrings above definitions | |

Parser rules support Python, TypeScript, and JavaScript. Rules that need judgment
are listed as not checked; `/tva:audit` judges them.

**Limits.** TVA catches honest mistakes. It does not stop an agent that edits
`rules.json`, adds `tva-ignore`, or uses `--no-verify`. It checks shape, not
quality.

## Develop

```bash
npm install            # TypeScript, for the adapter tests
uv run pytest
```

## License

MIT.
