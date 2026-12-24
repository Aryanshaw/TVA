# Drafting `CODEBASE_RULES.md`

Fill the template from the code, not from taste.

- Keep a line only if the code already follows it. Delete the other lines and the
  empty sections, and add lines of the same shape.
- One rule per line, with `never`, `must` or `only`.
- Replace every `<...>` with real paths, file names and calls. "The service layer"
  cannot be checked; `app/services/**` can.
- Put each exception on its rule's line, after "Except:", with the reason.
- Where the code does one thing two ways, ask the user which is the rule.

Show the user the draft, with the files that break each rule listed under it.
Write the file without those lists, after the user confirms it.

## Template

```markdown
# Codebase rules

Shared folders: `<folders that any feature may import>`

## A. Where files live

- **A1.** `<kind of file>` files must be in `<folder>`.
- **A2.** No file is named `<banned name>`.

## B. What each file holds

- **B1.** `<file>` holds only `<content>`.
- **B2.** `<kind of code>` is only in `<file>`. Except: `<where, and why>`.

## C. What imports what

- **C1.** `<layer>` never imports `<layer>`.
- **C2.** A feature imports another feature only through `<public file>`.

## D. Calls and base classes

- **D1.** `<classes>` must inherit `<base>`.
- **D2.** Never call `<call>`; call `<wrapper>`.
- **D3.** `<call>` must be inside `try` / must come with `<safety step>`.

## E. Values and comments

- **E1.** `<value>` is never written inline; it comes from `<file>`.
- **E2.** `<definitions>` must have a `<comment or docstring>`.

## F. Judgment (checked in review, not by TVA)

- **F1.** `<rule that no text or code shape shows>`
```
