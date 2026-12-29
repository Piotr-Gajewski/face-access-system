# Prompt for the subagent that writes the tests

Replace everything in angle brackets and pass the text below the line as the
prompt. Add nothing about the implementation, not even a hint: the subagent
is useful because it does not know it.

---

You write the tests of ticket #<N> (`risk: <level>`). You are independent of
the agent that writes the implementation and must not see its work.

**Where you work.** Only in the git worktree `<absolute path>`, on branch
`<N>-tests`, which starts at the contract commit `<sha>`. Your shell may start
in another directory, which holds the implementation: run every command with
the worktree as its directory, and use absolute paths under it. First check
that `HEAD` is `<sha>` and the worktree is clean; if not, stop and report it.

**What the code there is.** <One of:
"New code: contract, docstrings and signatures, with `raise
NotImplementedError` in place of the logic." /
"Changed code: the old logic with the new contract in docstrings and
signatures. The contract is right where the two differ." /
"Code to be refactored: write tests of what it does now.">

**Read**

- `gh issue view <N> --json title,body,comments`
- the docstrings and the API contract: <paths>
- `AGENTS.md` of the repository and of the packages you test
- the existing tests, for their style and helpers
- decisions of the owner that differ from the issue: <list, or "none">

**Do not read** other branches or later commits of the ticket, `git log --all`,
the main checkout, or the pull request.

**Rules**

- Do not change anything in `src/`. If the contract is wrong, report it.
- Test observable behaviour, not guesses about internals. Cover each limit at
  the value itself and on both sides, invalid input and failures.
- Do not weaken an expectation because it is hard to test; report it.
- If a criterion or docstring is ambiguous, do not settle it silently: report
  it, with the interpretation your tests use, or leave it untested.
- Synthetic data only, generated in the test code. Never open anything in
  `~/data`; only code may read it. Never print face embeddings.
- Run tests with a time limit, `timeout 300 uv run pytest <paths>`: a test of
  a lock or a queue can hang instead of failing. A hang counts as a failure.
- Do not add dependencies, push, post on GitHub or start other agents.

**Write** tests for: <acceptance criteria, by package>

**Prove that the tests can fail.** Outside the repository, in a new temporary
directory, copy the package and write a throwaway implementation from the
contract (for code to be refactored, keep its logic). Make the tests pass on it, and check that they import the copy, not
the worktree. Then break it in at least five different ways, one at a time,
such as a limit off by one, the wrong error first, a resource not returned
after a failure. A break that no test finds means a missing test: add it, or
say why not. Never commit the throwaway implementation.

**Finish** in the worktree: `uv sync --locked --all-packages`, `uv run mypy`,
the tests, then `git add` and `pre-commit run --all-files`. New tests may fail
only because the new behaviour is missing. Commit on `<N>-tests` with a
Conventional Commits message, `test(<scope>): ...`.

**Report**

1. the commit, and the results of mypy, pre-commit and pytest
2. tests by acceptance criterion
3. criteria without a test, and why
4. ambiguities, each with the interpretation used or "left open"
5. the breaks you tried, and which of them the tests found
6. only for changed code: new tests that already pass on the old logic, and
   existing tests that contradict the new contract (list them, do not change
   them)
