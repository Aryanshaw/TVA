#!/bin/sh
# Installs the tva command and, when Claude Code is present, the TVA plugin.
# Run it again to update. It writes nothing into the current folder.
set -eu

repo=https://github.com/Aryanshaw/TVA.git

die() {
    echo "tva install: $*" >&2
    exit 1
}

# Everything runs from main, so a half-downloaded script does nothing.
main() {
    command -v git >/dev/null 2>&1 || die "git is needed"

    if command -v uv >/dev/null 2>&1; then
        uv tool install --force --reinstall "git+$repo" </dev/null
        bin=$(uv tool dir --bin)
    elif command -v pipx >/dev/null 2>&1; then
        pipx install --force "git+$repo" </dev/null
        bin=$(pipx environment --value PIPX_BIN_DIR)
    else
        die "install uv (https://docs.astral.sh/uv/) or pipx, then run this again"
    fi

    if command -v claude >/dev/null 2>&1; then
        claude plugin marketplace add "$repo" </dev/null
        claude plugin marketplace update tva </dev/null
        claude plugin install tva@tva </dev/null
        claude plugin update tva@tva </dev/null
        next="Next: open your project in Claude Code and run /tva:init"
    else
        next="Claude Code was not found, so the plugin was not installed. Run this again after you install it."
    fi

    # The git hooks and the plugin call tva by name.
    command -v tva >/dev/null 2>&1 || echo "Add tva to your PATH:  export PATH=\"$bin:\$PATH\""
    echo "TVA is installed. $next"
}

main
