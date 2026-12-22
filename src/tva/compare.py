"""New findings = those in "after" that no "before" already has."""
from collections import Counter

from .checks import Finding


def new_findings(after: "list[Finding]", befores: "list[list[Finding]]",
                 renames: "dict[str, str]") -> "list[Finding]":
    here: "Counter[tuple]" = Counter()   # (key, path): the most any one version had there
    total: "Counter[tuple]" = Counter()  # key: the most any one version had anywhere
    for before in befores:
        at: "Counter[tuple]" = Counter()
        keys: "Counter[tuple]" = Counter()
        for finding in before:
            key = tuple(renames.get(part, part) for part in finding.key)
            at[key, renames.get(finding.path, finding.path)] += 1
            keys[key] += 1
        here |= at
        total |= keys

    # first, each finding that stayed where it was
    rest, stayed = [], Counter()
    for finding in sorted(after, key=lambda f: (f.path, f.line)):
        if here[finding.key, finding.path] > 0:
            here[finding.key, finding.path] -= 1
            stayed[finding.key] += 1
        else:
            rest.append(finding)
    # then the ones that moved: as many as one version had and did not keep in place
    moved = total - stayed
    out = []
    for finding in rest:
        if moved[finding.key] > 0:
            moved[finding.key] -= 1
        else:
            out.append(finding)
    return sorted(out, key=lambda f: (f.path, f.line, f.rule_id))
