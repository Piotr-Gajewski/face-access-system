---
name: start-ticket
description: Checks whether a GitHub issue is ready, proposes a plan before any work begins, and says how a subagent writes the tests once the plan is approved. Use when the user wants to begin a ticket, e.g. "start #12" or "zacznij #12". Not for questions about a ticket, such as "what is #12 about?".
---

# Start a ticket

Sections 1 to 3 are read-only until the owner approves the plan: no file
changes, branches, comments or board changes. Do not run project scripts, not
even in a check mode.

One command per call, from the repository root: no `&&`, `;`, loops or `cd`.
One part that needs permission blocks the whole chain, and `cd` persists, so
`gh` and `git` may end up in another repository.

## 1. Read

- `gh issue view N --json number,title,body,state,labels,comments,projectItems`
  (`--comments` prints nothing when there are no comments)
- The same for every issue it depends on. Judge by issue state, not the board.
- `git fetch`, then `git status -sb`
- The Definition of Ready, only this section of the 25 KB file:
  `sed -n '/^### Definition of Ready/,/^### Definition of Done/p' CONTRIBUTING.md`

## 2. Check

Report each result, also when it is fine:

- every item of the Definition of Ready
- dependencies are closed
- on `main`, clean, level with `origin/main`

If the issue is closed, not ready or blocked, **stop here**: say what is missing
and what to do first (for an L ticket, propose a split). No plan, no research,
unless the user asks for a plan anyway; then mark what it assumes.

If only the working tree is the problem, say so and continue.

If only the `risk:` label is missing, read the levels with
`sed -n '/^### Risk/,/^### Sprints/p' CONTRIBUTING.md`, propose one with a
reason and continue. Do not add the label before the owner agrees.

## 3. Plan

- files to create or change
- how each acceptance criterion will be verified
- who writes the tests, and why (table below)
- if there are tests: the exact limits of the contract. Is the value itself
  allowed, which error wins when two apply, what does an empty value or zero
  mean? Settle here what the criteria leave open.
- out of scope
- questions, each with a recommendation

Wait for approval. It covers the plan only; ask separately before anything
the repository rules require asking for.

| Change | Who writes the tests |
|---|---|
| New or changed behaviour: an endpoint, a function, a setting, a rule | subagent |
| Small change: the expected result is obvious and one or two tests are enough, e.g. a bug fix | main agent |
| `risk: high`, also when small | subagent |
| Refactoring: the behaviour stays the same | nobody; the existing tests pass unchanged. Code without tests: a subagent writes them first |
| Nothing to test: documentation, configuration, a workflow without code of its own, also at `risk: high` | nobody |

A refactoring that needs a changed test either changes behaviour or shows that
the test checked internals: tell the owner.

## 4. Tests by a subagent

Only when the approved plan says so; that approval covers starting the
subagent. The separation rests on instructions and a separate directory, not
on a technical barrier, so follow the order.

1. **Commit the contract** on the ticket branch: docstrings, signatures and
   the API contract, with the limits from the plan. New code has
   `raise NotImplementedError` in place of the logic; changed code keeps its
   old logic.
2. **Create the worktree** next to the repository, from that commit:
   `git worktree add -b <N>-tests ../face-access-system-tests-<N> <sha>`.
   Check with `git -C <worktree> log -1` that it is at the contract commit. If
   the branch already exists, it is left over from another session: do not
   reuse it, ask the owner.
3. **Start a fresh subagent** (`general-purpose`), in the background. Not a
   fork, which knows this conversation, and without the `isolation` option,
   because the worktree already exists. Its prompt is
   [references/test-prompt.md](references/test-prompt.md), filled in; pass it
   directly, not as a file next to other work.
4. **Write the implementation meanwhile and commit it.** Until then, do not
   read the tests or the subagent's report, so that the code follows the
   contract and not the tests.
5. **Merge the tests** into the ticket branch with
   `git merge --no-ff -m "test: ..." <N>-tests` and run them with a time limit:
   `timeout 300 uv run pytest <paths>`.
6. **Check the subagent's work;** its report is a claim, not proof:
   - `git diff --stat <sha> <N>-tests` shows changes only in test directories.
   - In the worktree, where the logic is missing or old, the tests of new
     behaviour fail, for that reason.
   - Its transcript shows no command that read the main checkout, another
     branch or the pull request. If you cannot read the transcript, say so.
   - Each acceptance criterion has a test, checked against the tests and not
     the report.
   - The tests find mistakes in the real implementation: with everything
     committed, break it in three ways of your own, one at a time, run the
     tests and undo each break with `git restore <file>`.

   Give the commands and results in the pull request, so that the owner can
   repeat them. A broken rule goes to the owner, also when the tests look good.
7. **Handle the results:**
   - A clear bug in the code: fix it and report it.
   - A dispute between a test and the code, or an unclear criterion: the owner
     decides.
   - Never change a test of the subagent without saying so. After a decision,
     commit the corrected contract on `<N>-tests` in the worktree, where the
     implementation is not visible, and send the same subagent a message with
     the decision. Merge again. If it can no longer be reached, start a new
     one with the same prompt and the decision.
8. **Report to the owner** in one short table: failing tests, ambiguities with
   the interpretation used, criteria without a test. Then one line on the
   breaks the tests did not find, one on the checks of step 6, and one with the subagent's tokens and time.
9. **Clean up** when the tests are merged and no dispute is open. Ask the
   owner first, then, from the ticket branch: `git worktree remove <worktree>`
   and `git branch -d <N>-tests`. If git refuses, find out why; do not force.

Reply in the language the user writes in.
