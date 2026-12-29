<!--
Title: type(scope): description, e.g. feat(web): add login page. The scope and a ! for a breaking
change are optional. The title becomes the commit on main and the changelog entry, and a check fails
if it does not follow the format.

Allowed types: `feat`, `fix`, `docs`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`
-->

## Summary

<!-- What does this change do and why? One or two sentences. -->

Closes #

## Changes

-

## Criterion → evidence

<!--
One row for each acceptance criterion in the body of the issue. Evidence is the name of a test, a
command with its result, a measurement with its script, or a place in a file. Otherwise write "not
met" and the reason, e.g. left for another pull request.
-->

Tests are in `<file>`.

| Criterion | Evidence |
|---|---|
| | |

## How it was tested

<!-- Commands run, tests added, manual checks. -->

## Checklist

Full [Definition of Done](https://github.com/Piotr-Gajewski/face-access-system/blob/main/CONTRIBUTING.md#definition-of-done).

- [ ] PR title follows [Conventional Commits](https://github.com/Piotr-Gajewski/face-access-system/blob/main/CONTRIBUTING.md#commits)
- [ ] Acceptance criteria of the ticket are met
- [ ] Tests pass locally and in CI
- [ ] Documentation or ADR updated (or not needed)
- [ ] No secrets, biometric data, recordings, datasets or restricted model weights
