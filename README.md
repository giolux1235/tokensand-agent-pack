# Tokens& Agent Pack

Check an AI workflow change in your repository and see which cases failed.

## Check a change with Codex or Claude Code

Install the skill once for both coding agents.

```sh
npx --yes skills@1.9.0 add giolux1235/tokensand-agent-pack --skill tokensand-agent-pack --agent codex claude-code --global --yes
```

In a new agent session, open the repository and ask for a check.

> Use Tokens& to check this change and show me what failed.

The agent runs your existing offline workflow tests and names the failing cases. Local checks need no Tokens& account or provider key. If your project has no covering test yet, start with [a local example](https://tokensand.com/agents/install#first-local-check).

To install or update in a single repository, run the same `add` command there without `--global`. To update a global copy, rerun the global command. Choose one host with `--agent codex` or `--agent claude-code`. If Codex also has a marketplace copy, select `$tokensand-agent-pack` in a new session to use the repository skill.

## Install automatic workflow checks

With your npm project open in Codex or Claude Code, paste this once.

```text
Set up Tokens& once in this npm project. Reuse observe.workflow.mjs or create it around our actual workflow with named checks, synthetic tool responses and a zero provider budget. Run npx --yes https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.31/tokensand-workflow-check-0.1.31.tgz --install-test. Append --github for a self-contained workflow at a GitHub repo root. Run npm test and show any failed or unscored checks. If the Git working tree started clean, commit only the setup locally, including a check that found a real bug. If Git needs my approval or the tree started dirty, leave my edits intact and list the setup files I need to commit. Keep results local unless I connect hosted reporting.
```

To install from a terminal, run this from the GitHub repository root with a self-contained offline `observe.workflow.mjs` that exercises your app.

```sh
npx --yes https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.31/tokensand-workflow-check-0.1.31.tgz --install-test --github
```

Run the same install command to update an existing generated setup. Commit the setup files so teammates get the same checker. `npm test` runs it alongside the project’s tests. `npm run test:tokensand:watch` rechecks the workflow when you save an imported project file. For files read from disk, list prompts or policies in `sourceFiles` and scoring fixtures in `evaluatorSourceFiles`, using paths relative to `observe.workflow.mjs`. For full Node diagnostics, run `npm run test:tokensand:watch -- --verbose`. Stop watching with Ctrl+C.

Copy the replay for the first failing case. If another case hits its deadline, the checker also prints its replay. It runs that case at least three times and shows which instrumented tools returned, rejected, or were still running at the deadline. An unscored check needs attention even when another check already failed. Fix the failure, restore the missing score and rerun the full suite.

On Vercel AI SDK 7 the replay also names the SDK tools that ran in each trial. To inspect a known non-sensitive numeric return or other scalar, prefix the printed command with `TOKENSAND_TOOL_RESULT_FIELD=.`. For an object, select a field such as `TOKENSAND_TOOL_RESULT_FIELD=count`. The terminal tells you whether that field changed on the way to the model. Check the expected answer to decide whether the change was correct. The selected values stay in the private file named on stderr.

To inspect a native Node test with the global Agent Pack installed, run `node --import "$HOME/.agents/skills/tokensand-agent-pack/scripts/trace_ai_sdk_7.mjs" --test YOUR_TEST`.

GitHub runs self-contained cases on pull requests and default-branch pushes. The job has read-only repository access, with networking disabled during evaluation. Its summary shows case counts and the tested revision. Omit `--github` for a local-only install or a service inside a monorepo. To disconnect, revert the setup changes.

## Run a shared Tokens& project

With the skill installed, give your coding agent the public `tokensand.com/p/…` link and ask:

> Run this shared project’s example locally. Show me which cases fail and whether the documented repair passes.

The agent opens the edition the publisher linked and runs its checks in a separate checkout. To find that edition yourself with a global skill install, use the public project link.

```sh
python3 "$HOME/.agents/skills/tokensand-agent-pack/scripts/inspect_shared_project.py" 'https://tokensand.com/p/transaction-cursor-check-1'
```

Open the linked file and inspect its instructions. For a README, check out its printed revision before running commands that use relative paths. If the publisher linked only a repository, record the revision you actually test. For the cursor example above, run these commands from the root of the linked checkout at its printed revision. The second run enables the documented repair.

```sh
checker="$HOME/.agents/skills/tokensand-agent-pack/scripts/check_workflow.py"
python3 "$checker" --offline-workflow ./examples/incremental-sync.py
FIX_CURSOR=1 python3 "$checker" --offline-workflow ./examples/incremental-sync.py
```

**Check your own project** opens setup for your own app.

To check a repair in your repo, ask your agent: “Check this change against the last release. Which cases failed, and does the fix pass the original checks?” The agent pins the earlier commit, checks for missing cases and changed pass criteria, and runs the current suite. When running a named case yourself, pass the whole selector as one argument, for example `--case="-expedite / priority (EU)"`.

### Review a release with a teammate

To diagnose a **hosted** run, open its private result and choose **Frozen test and trial details → View saved outputs**. If you have the original Node SDK run directory, ask your coding agent to inspect the case there, even when hosted output capture was off. With the global Agent Pack installed, run this from your project:

```sh
node "$HOME/.agents/skills/tokensand-agent-pack/scripts/inspect_hosted_trial.mjs" RUN_DIRECTORY --result PRIVATE_RESULT_URL_OR_UUID --case CASE_ID --trial 1
```

For a project-local install, use `.agents/skills/tokensand-agent-pack/scripts/inspect_hosted_trial.mjs` from the repository root. This reads the original local journals and shows both versions’ recorded checks, workflow duration and tool timings. Add `--field stock` or `--field /cursors/east` to see one known non-sensitive scalar. A pointer such as `/items/0/count` selects an array element. Long or sensitive text is omitted. If the plan is elsewhere, add `--plan PATH_TO_PLAN_JSON`. The command matches the saved trial metadata locally. The selected value comes from the journal on disk. Successful tool calls alone cannot identify which call caused a wrong answer. A rerun gives you a new observation.

To find which cases changed without knowing a tool name, replace `--case CASE_ID --trial 1` with `--tool-time`. It lists each case’s median change in recorded tool time, slower and faster repetitions, and calls before and after. Overlapping spans count once, even when a repair replaces several tools with one. A pipe returns JSON. Only the frozen plan and final result files are needed.

Did one tool slow down repeatedly? Replace `--trial 1` with `--tool TOOL_NAME`. The command reads `plan.json` and `result.json`, compares each repetition, and lists the trials where that tool was slower or faster by more than 5 ms. Timed calls that returned an error count toward active time and are identified in `failedCalls`. Overlapping calls count once. Set your own tolerance with `--min-delta-ms N`. If the tool was renamed or a trial has incomplete timing, the command reports why and exits 2.

Use the same pinned private Node SDK for both runs. The reviewer recognizes 0.7.7, 0.7.8 and 0.7.9. From a clean candidate checkout, choose the earlier release tag and its saved run. Declare the app code in `sourceFiles`. If the scorer changed, the reviewer flags the saved result for review.

```sh
npx --yes https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.32/tokensand-workflow-check-0.1.32.tgz --review-release REFERENCE_RUN CANDIDATE_RUN --reference RELEASE_TAG --all-cases --note review.html
```

If the selected case already failed in the earlier release, use the earlier checkout to score the saved outputs with its original checks. Run the same checker with `--review-repair REFERENCE_RUN CANDIDATE_RUN --case CASE_ID --original-checkout EARLIER_SERVICE`. If you only have the saved runs, omit `--original-checkout EARLIER_SERVICE` to compare the recorded scores.

Open `review.html` to see the blocking cases, their scores and both Git revisions. Review the case names before sharing the note. Keep your run directories and private inputs and outputs on your machine.

Save `review.html` in the trusted candidate checkout. For a release decision, take the accepted Git tag and required case IDs from your team's release checklist. Replace the placeholders below and repeat `--case` for every required ID.

```sh
npx --yes https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.32/tokensand-workflow-check-0.1.32.tgz --recheck-release ./review.html --reference RELEASE_TAG --case=REQUIRED_CASE_1 --case=REQUIRED_CASE_2 --run
```

A missing required case exits `2`. Request a new note covering that case. A verified regression exits `100`. Exit `0` confirms the cases you named passed the earlier scorer.

To review just what a teammate shared, use `--all-cases` in place of the case flags. On a selected note this covers only the cases its author included. Report which cases passed. Omit `--run` to preview the note safely (exit `2`). Replay repeats the recorded 3–10 trials, or three when counts are absent. If the note covers fewer trials than the committed workflow, request a note from a full run. Self-contained workflows need no private SDK or account for replay. For offline use, install the archive once and use `tokensand-check`.

A recorded failure that passes in isolation stays inconclusive. Compare the two pass counts. Replay omits application environment variables, so reproduce the original worker settings. For example, put `{"bufferSize":16}` in the failing case input and have the worker use it. If earlier cases change shared state, rerun the full workflow in its original order.

### Review an existing Vitest test

From the full Agent Pack install, use Python 3.9+ and each trusted checkout’s locally installed Vitest 4. Run the existing offline test files directly. With the global install above, run this from the later checkout:

```sh
python3 "$HOME/.agents/skills/tokensand-agent-pack/scripts/review_vitest.py" --replay-original-tests --before-root ../before tests/orders.test.ts
```

To decide between two proposals, run the baseline once and review each checkout against it:

```sh
python3 "$HOME/.agents/skills/tokensand-agent-pack/scripts/review_vitest.py" --replay-original-tests --before-root ../before --after-root ../proposal-a --after-root ../proposal-b tests/orders.test.ts
```

Each proposal gets a submitted verdict and an original-test score. The reviewer reuses an unchanged suite. When selected tests or declared control files changed, it recreates the candidate in a private temporary directory, confirms its submitted result there, then reruns it with the baseline versions of those files. A green original replay leaves a changed-test HOLD in place. Share the same command to reproduce both results. Exit 0 verifies all proposals, 100 includes a hold, and 1 means at least one result was unavailable.

To give a teammate a PR summary, use `--markdown`. It runs the original-suite review and prints the clean Git revisions, pass counts, decisions and next actions. Proposal numbers follow the order of the candidate roots. An edited checkout is marked **Uncommitted** and an unconfirmed revision is marked **Unavailable**. To reproduce the counts, the teammate needs the same checkouts, dependencies, selected files and options.

```sh
python3 "$HOME/.agents/skills/tokensand-agent-pack/scripts/review_vitest.py" --markdown --before-root ../before --after-root ../proposal-a --after-root ../proposal-b tests/orders.test.ts > ../review.md
```

Write the note outside the reviewed worktrees. Open it before sharing. In a trusted GitHub job, use `>> "$GITHUB_STEP_SUMMARY"` to append it directly. The Markdown omits paths, test names and test output. A shareable decision requires the same clean revisions before and after execution. Unconfirmed or uncommitted revisions return 1 even when local test counts are available.

To verify a received note, use the same Agent Pack, clean checkouts, proposal order and test selection. On that command replace `--markdown` with `--verify-markdown ../review.md` and remove the redirect. This reruns the tests locally and checks the aggregate SHA-256 covering the selection, reviewer, Vitest versions and named outcomes. A reproduced verified result exits 0, a reproduced hold exits 100, and a mismatch or incomplete result exits 1. The verifier reads a standalone note up to 256 KiB. Obtain the checkout locations and test selection separately from a trusted teammate.

Original replay uses the current tracked files at each Git worktree root, including tracked edits, and the candidate’s installed dependencies. It supports up to 4,096 tracked files and 64 MiB per checkout. Untracked or ignored files outside `node_modules`, escaping or chained links, submodules, credential-file layouts, or other tracked changes outside the named service/tests/controls make the original score unavailable. Use `--test-source FILE` for a tracked fixture whose baseline bytes define the expected result. Use the worktree roots and a repository-relative test path such as `packages/orders/tests/orders.test.ts`. Package subdirectories are unsupported because a test may read a parent fixture. Contained relative links to tracked files or directories are supported. Use trusted offline suites independent of Git history, account state and external files. Omitting `--replay-original-tests` reviews submissions within the observed suite and declared controls.

Claude Code can use `$HOME/.claude/skills` instead. For a project-local install use `.agents/skills` or `.claude/skills`. Install each checkout’s locked dependencies first. `--config vitest.special.config.ts` selects an explicit config. The adjacent module with the same basename as the selected test is recognized as its implementation. Otherwise add `--implementation src/orders.ts` for the intended change. Reserve this flag for code under test and keep expectations as controls. Declare external fixture files read through the filesystem with `--test-source FILE`. Use `--show-names` locally to see the failing file and case title, which may contain private fixture data.

Each side runs fresh in CI mode with snapshot updates disabled and application environment variables omitted. Verification requires an ordinary failing case to recover with the same named cases, checked inputs and a fully passing candidate. Results cover the selected files in one project. The reviewer checks reached local Vite modules, active config and setup, package manifests, standard snapshots and directly named file snapshots. A changed helper or a dynamic file snapshot holds the decision. Arbitrary filesystem reads, external packages and environment-dependent behavior need separate review. Use trusted offline suites; the runner does not sandbox their network or filesystem access. The reviewer sends no data.

### Connect existing Vitest results to my private app

Enable **Repository checks** in your [private app](https://tokensand.com/dashboard/agents?mode=developer&setup=repo). Install the [Vitest reporter](packages/vitest-checks/README.md), keep your existing reporters, and select one trusted acceptance-test file. Future full `npm test` runs send its ordinary pass/fail counts. Local repair reviews stay local.

### Review an existing Python test

From the later checkout, ask Codex or Claude Code to compare the same pytest target across both revisions. To update an existing skill, rerun the [Agent Pack install command](#check-a-change-with-codex-or-claude-code) and start a new session. With the global skill installed, you can run the reviewer directly.

```sh
python3 "$HOME/.agents/skills/tokensand-agent-pack/scripts/review_pytest.py" --run --before-root ../earlier-service tests/test_workflow.py
```

Choose a trusted offline test file or a pytest node ID. Each checkout uses its own `.venv` when present, otherwise the Python running the reviewer. For another environment, pass its interpreter path with `--before-python` or `--after-python`. For a project-local skill, use `.agents/skills` or `.claude/skills` in the script path.

To review competing repairs, add `--after-root ../proposal-a --after-root ../proposal-b` to the same command. Each proposal gets its own verdict in the order supplied. Pytest reruns the baseline for each pair to verify imports against the correct checkout. If you request private reports, supply one distinct `--failure-report` path per proposal in the same order.

The reviewer holds unexpected passes, skipped cases, incomplete runs and changed tests for review. An unexpected pass means the assertion passed while its expected-failure marker was active. The command exits 0 when every proposal passes, 100 when any proposal is held, and 1 when any decision lacks usable evidence. Tests and plugins keep their own network and tracing settings.

To see why a case failed on that run, save its original pytest message. The report includes full case IDs and may contain private assertion values. Keep it outside the repository. If your CI already saved JUnit XML, read the failed case there directly.

```sh
review_dir="$(mktemp -d "${TMPDIR:-/tmp}/tokensand-review.XXXXXX")" && (
  umask 077
  review_exit=0
  python3 "$HOME/.agents/skills/tokensand-agent-pack/scripts/review_pytest.py" --run --before-root ../earlier-service --failure-report "$review_dir/failures.json" tests/test_workflow.py > "$review_dir/verdict.txt" 2>&1 || review_exit=$?
  cat "$review_dir/verdict.txt"
  printf 'Review files: %s\n' "$review_dir" >&2
  exit "$review_exit"
)
```

The file groups failures by checkout and pytest phase. Each side keeps up to 100 messages and marks any omissions or truncation. The terminal summary keeps its existing redaction.

For an authorized teammate, keep **both** files from that run: `verdict.txt` explains the decision and changed controls; `failures.json` explains the original failure. Exit 1 means the pair is unavailable; read the setup error first. Empty candidate diagnostics alone do not prove a repair. Ask: **“Read this saved review, name the blocking case and any changed controls, and say whether a recovery was recorded.”** These are recorded results, not a fresh check of current code. Include the exact checkout identities and test selection separately; rerun if that pairing is uncertain. A green-to-green result records passing checks without an observed repair. Keep the private files out of public project posts and PR summaries.

The reviewer checks each case’s test definition, its active checkout-local fixtures, ancestor `conftest.py` files and pytest configuration. Switching a case from the real implementation to a test double holds the review when it changes the fixture definition used. An edit anywhere in an exercised fixture file also holds it. Declare other assertion helpers and data files with `--test-source PATH`.

Collected plain parameters count toward case identity even if the pytest ID stays the same. For opaque objects, parametrize with a stable plain value and build the object in a fixture.

For a shared editable environment, the reviewer checks that project modules load from the checkout being tested. It holds the decision when a module loads from the wrong checkout.

Ask your agent for a private release handoff. **“Show one expected and observed result per candidate, where each value came from, and which cases you checked.”**

To keep the outcomes from the original runs for a teammate, have pytest write JUnit XML when you run each revision. Use the same shell for both checkouts and keep both sets of test sources.

```sh
# From the earlier checkout
export REVIEW_DIR="$(mktemp -d)"
python -m pytest --junitxml="$REVIEW_DIR/before.xml" tests/test_workflow.py
# From the repaired checkout
python -m pytest --junitxml="$REVIEW_DIR/after.xml" tests/test_workflow.py
```

Point the reviewer at the two saved reports and both checkouts. Add any shared fixture, scorer helper or data file with another `--test-source PATH`. Review the summary before sharing it. Raw XML can contain assertion text, parameter values and captured output.

```sh
python3 "$HOME/.agents/skills/tokensand-agent-pack/scripts/review_pytest.py" "$REVIEW_DIR/before.xml" "$REVIEW_DIR/after.xml" --before-root ../earlier-service --after-root . --test-source tests/test_workflow.py
```

XML can report a non-strict unexpected pass as an ordinary pass. Use the native run for that decision. [pytest expected-failure behavior](https://docs.pytest.org/en/stable/how-to/skipping.html#strict-parameter)

### Show my existing pytest results in Tokens&

Open **Repository checks** in your [private app](https://tokensand.com/dashboard/agents?mode=developer&setup=repo) and enable it. In the Python environment that already runs your workflow tests, use the app’s `TOKENS_OBSERVE_INGEST_URL` and `TOKENS_OBSERVE_API_KEY`. Run these commands once from your trusted checkout, replacing `APP_ID` and the file path.

```sh
python -m pip install https://github.com/giolux1235/tokensand-agent-pack/releases/download/pytest-checks-0.1.4/tokensand_pytest_checks-0.1.4-py3-none-any.whl
python -m tokensand_pytest connect APP_ID tests/test_workflow.py
```

Run pytest as usual. A focused case stays local. For private counts, run the complete enrolled file, for example `python -m pytest -- ./tests/test_workflow.py` from this checkout. After delivery, open **Private checks** in your terminal for this app’s recent counts. In Codex, Claude Code or a piped shell, run `python -m tokensand_pytest results` to get the same link. Case names and tracebacks stay local. This requires Python 3.10+ and pytest 7+. If this workflow already sends Tokens& checks, keep its existing reporter.

For offline delivery, add `--queue-offline` when connecting. The next connected check or `python -m tokensand_pytest sync` retries counts for up to seven days. Run `python -m tokensand_pytest disconnect` to stop reporting from this checkout and discard its pending counts. A new checkout needs its own connection.

The queue holds up to 256 runs. If a check reports `queue full`, that run’s counts were not saved: restore connectivity, sync until drained, then rerun the complete enrolled file.

Upgrade every sender in a shared checkout to pytest 0.1.4 and [standalone v2](https://github.com/giolux1235/tokensand-agent-pack/releases/download/v0.1.79/tokensand_repo_checks-v2.py) before overlapping runs with explicit sync. These versions keep completed counts durable while another sender awaits an acknowledgment. Existing pending IDs and completion times survive a sequential upgrade. Older running clients still use the old queue lock; stop them before upgrading. Repeating connect for the same active app and file preserves existing queue consent. Disconnect erases pending counts and invalidates an ongoing native run, even if the same app is immediately reconnected.

The standalone download retains `report_checks(scores, run_id=...)`, `connect`, `sync`, and `disconnect`. On a repeated standalone `connect APP_ID`, omitting the queue flag preserves the queue only for the identical active endpoint, app and server connection. A new connection defaults to no disk queue. Use `--queue-offline` to opt in or `--no-queue-offline` to discard pending counts and opt out. The unversioned download remains compatible; v2 is generated from the same transport as the native adapters. No prompts, responses, assertions or test names enter this queue.

### Run a local check without installing a package

Save the checker for your language in your repository. Run it with your own trusted workflow file.

| Download | Command |
| --- | --- |
| [Node.js checker](https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.31/tokensand-first.test.mjs) | `node tokensand-first.test.mjs --offline-workflow ./observe.workflow.mjs` |
| [Python checker](https://github.com/giolux1235/tokensand-agent-pack/releases/download/python-check-0.1.16/test_tokensand_first.py) | `python3 test_tokensand_first.py --offline-workflow ./my_workflow.py` |

Set `repetitions` to an integer from 1 to 10 to run every case that many times. Omit it to run each case once. Append `--case ID_A --case ID_B` to repeat only those cases, at least three times each. An ordinary local check exits `0` when its checks pass and `1` on a failed or unscored check. An invalid case selection or repetition count exits `2`. For expected and actual values, select one case with `--case CASE_ID --inspect-values` and open the private file it prints. Delete it after debugging.

If a hosted reservation reports 20 retained comparisons, use the command above for your trusted, offline candidate. It checks your current code immediately and keeps the result on your machine. Preserve the original run directory for hosted review.

For a first run, omit `--offline-workflow` and its path. The bundled retry example deliberately fails when the same tool call runs twice.

### Did a group of cases regress?

On each private result, choose **Download check results**. From the same workflow, put the earlier export first and pass the case and check IDs from your release checklist.

```sh
node "$HOME/.agents/skills/tokensand-agent-pack/scripts/review_check_group.mjs" before.txt after.txt --brief --case delivery-stop --case telemetry-lookup --check top_result
```

Omit `--brief` for JSON. The review shows scores for the selected checks across the full dataset and your selected cases. It lists the trial numbers that regressed within each experiment and the case/check IDs still failing after the change. The readout includes both experiment IDs, the SDK-reported Git revision when available, and any recorded runtime warnings. It reads local text. Exit 0 means all selected candidate checks passed in the later complete evidence, 1 means some failed, and 2 means the evidence is incomplete or incompatible. The numbers come from the exports and do not certify a new run.

### Did my fix pass the original checks?

With the skill installed, ask Codex or Claude Code to review one case using your before and after run directories and the earlier service checkout. The reviewer scores the saved outputs using your original checks. It keeps inputs and outputs on your machine.

For a project-local Codex install, run this from the later service directory:

```sh
node "$(git rev-parse --show-toplevel)/.agents/skills/tokensand-agent-pack/scripts/review-repair-v1.mjs" BEFORE_RUN_DIR AFTER_RUN_DIR --case CASE_ID --original-checkout EARLIER_SERVICE
```

For Claude Code, use `.claude/skills` in the same command. You can also [download the standalone reviewer](https://github.com/giolux1235/tokensand-agent-pack/releases/download/repair-review-1.0.0/review-repair-v1.mjs) once and use that file from any service. Use two saved offline Node SDK runs with Git revisions, declared scorer files and the same case. Install the service’s pinned SDK and the earlier checkout’s dependencies first. Exit `0` confirms the selected repair under the recorded checks, `100` holds it, and `1` means setup or evidence needs attention.

To compare both zero-budget callbacks, run the downloaded Node checker from your service:

```sh
node ./tokensand-first.test.mjs --offline-workflow ./observe.workflow.mjs --compare-baseline --case CASE_ID
```

After `--install-test`, use `./tokensand-check.mjs` in the same command. With a project-local Agent Pack install, use `.agents/skills/tokensand-agent-pack/scripts/check_workflow.mjs` for Codex or `.claude/skills/tokensand-agent-pack/scripts/check_workflow.mjs` for Claude Code in the same command. List imported scorers and scoring data in `evaluatorSourceFiles`, relative to the adapter. Only declared files are checked for changes.

The first failed or unscored candidate check appears on stderr while the suite runs. The final report names new, existing, recovered and unscored checks by trial. A missing score or a candidate failure exits 1. Invalid setup or different fixtures exit 2. Set `timeoutMs` on your adapter, or paired runs use a 30-second deadline per trial. This check runs local, trusted code.

For a release gate, save your team's required IDs once in the service's `package.json`. After `--install-test`, replace these example IDs with yours:

```sh
npm pkg set 'scripts.test:release=node ./tokensand-check.mjs --offline-workflow ./observe.workflow.mjs --compare-baseline --require-case=duplicate-refund --require-check=one_debit'
npm run test:release
```

Repeat either requirement for additional IDs. The gate checks every current case and check. A missing required ID exits 2 and names the missing coverage. Add `--case` only for a focused run that includes every required case. Keep the required IDs in trusted release configuration. To check whether a scorer itself changed since an earlier release, use the original-checkout reviewer above.

### Check a Python workflow

In your project’s virtual environment, install the checker and run your trusted local workflow:

```sh
python3 -m pip install https://github.com/giolux1235/tokensand-agent-pack/releases/download/python-check-0.1.16/tokensand_workflow_check-0.1.16-py3-none-any.whl
python3 -m tokensand_check --offline-workflow ./my_workflow.py
```

To see which checks a change broke or fixed, run both trusted offline callbacks on the same JSON fixtures:

```sh
python3 -m tokensand_check --offline-workflow ./my_workflow.py --compare-baseline
```

For a release gate, save this command in your existing test target or CI job. Replace the SQLite example IDs with your team's required case and check IDs:

```sh
python3 -m tokensand_check --offline-workflow ./my_workflow.py --compare-baseline --require-case=resume-tied-page --require-check=complete
```

Repeat either requirement for more IDs. The gate runs the full declared suite. A missing required ID exits 2. Use `--case` only for a focused run that includes every required case. The required IDs verify coverage. Keep historical scoring rules in trusted version control.

An installed checker can run this command in a read-only checkout. The report names regressions, recoveries and incomplete checks by case and trial. For independent checks, return a function per check from `evaluate`, as in `{"route": lambda: check_route(output), "policy": lambda: check_policy(output)}`. If one raises, the others still run. An incomplete pair shows what each side scored. Exit 0 requires a passing candidate and complete baseline scores. Failures or incomplete scores exit 1. Setup or fixture mismatch exits 2. Append `--case CASE_ID` to focus on one case.

To inspect what the Python baseline returns for one case, ask Codex or Claude Code: “Use Tokens& to replay the baseline for CASE_ID and show me which check failed.” From the terminal:

```sh
python3 -m tokensand_check --offline-workflow ./my_workflow.py --case CASE_ID --inspect-values --variant baseline
```

Without `--variant`, the checker runs the candidate. The command prints the check result and a private local file path. The file holds the selected case’s final values for this fresh replay. To review an earlier hosted run, open its saved outputs.

If you edited `test_tokensand_first.py`, run `python3 -m tokensand_check --offline-workflow ./test_tokensand_first.py` after upgrading the wheel. This checks your saved workflow with the installed runner. Running the file directly or omitting the arguments uses the runner embedded in your copy.

For an async agent, import `asyncio` and return `asyncio.run(agent.ainvoke(item))` from `candidate(item, ctx=None)`. The optional second argument accepts the context passed by the private SDK’s workflow worker. Collect streamed replies before scoring them.

Try the [SQLite sync example](examples/incremental-sync.py) as `my_workflow.py`. The initial read passes. Resuming a page drops a record when two timestamps match. Rerun with `FIX_CURSOR=1` to verify the repair. Repeated full runs show each affected case and check with its trial counts. Use `--verbose` for individual trial reports, or `--case CASE_ID` for a detailed replay. Give an annotation prerequisite its own named check when the reviewer needs to distinguish a missing label from other unscored results. The summary shows how many trials failed and how many lacked a required score. An affected trial can appear in both counts.

### Check a Lovable project

In Lovable, open [Personal skills](https://lovable.dev/settings/personal-skills), choose **Import skills**, and paste this public skill directory. Import it once in each workspace where you want to use it.

```text
https://github.com/giolux1235/tokensand-agent-pack/tree/main/plugins/tokensand-agent-pack/skills/tokensand-agent-pack
```

In project chat, ask:

> /tokensand-agent-pack Check this change. Show which cases failed, then use the same cases to check my fix.

To include a Tokens& check in future full frontend test runs, ask **“Run my Tokens& workflow with the app’s frontend tests.”** Keep the generated test, its reporter, `observe.workflow.mjs` and the updated package files with the app. Requires Vitest 3.2+ with a Node worker. Local checks need no Tokens& account or ingestion key. [Frontend testing in Lovable](https://docs.lovable.dev/features/testing#frontend-tests)

For a release decision, include your workflow and any separate synthetic scoring fixtures as `--test-source` inputs to the [Vitest repair review](#review-an-existing-vitest-test). The native test shows failing case IDs locally and aggregate counts in CI. It skips GitHub pull requests. For PR coverage, use the [isolated GitHub workflow](#review-a-pull-request).

In a [GitHub-synced checkout](https://docs.lovable.dev/integrations/github), Codex or Claude Code can also run the workflow from the app directory:

```sh
npx --yes https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.31/tokensand-workflow-check-0.1.31.tgz --offline-workflow ./observe.workflow.mjs
```

Reviewing a shared preview? Give the maintainer the failing action and expected result.

Before connecting a Node workflow, check the tool and step labels reached by its candidate cases:

```sh
npx --yes https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.31/tokensand-workflow-check-0.1.31.tgz --offline-workflow ./observe.workflow.mjs --require-hosted-labels
```

A label warning names the required format and keeps the label private. The optional flag exits 2 for incompatible labels or when no instrumented call ran. A connected run verifies the full experiment.


For a working example, copy the [six-case quiz check](examples/lovable-study-review.mjs) to `observe.workflow.mjs` in a checkout of [SparkSage at the tested revision](https://github.com/tahsan2544/sparksage/tree/ab0bb8fa7c134d9baae19c3ec1aaeca6a7e85737). Run the command above on Node 24. It imports the app’s TypeScript parser and checks plain, fenced, prefaced, empty and malformed model replies. Append `--case markdown-json` to repeat that case three times. The original parser passes all six cases.

### Review a pull request

The automatic setup above runs self-contained Node cases on each PR. For workflows that need locally installed dependencies, you can share a revision-bound receipt instead. Save the [starter workflow](examples/github/starter-check.yml) as `.github/workflows/tokensand-starter.yml` in your repository. Commit it, your app changes and the offline `observe.workflow.mjs` you want to check. From that checkout, run the public checker.

```sh
npx --yes https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.31/tokensand-workflow-check-0.1.31.tgz --pr-receipt
```

With the Agent Pack installed in Codex or Claude Code, you can ask “Prepare the Tokens& result for a teammate to review. Show me what failed and leave it uncommitted.”

Exit 0 means every case passed. Exit 100 means at least one case failed, including a case where the workflow itself threw an error. Both write `.tokensand/starter-check.json`. If a scorer throws or omits a required score, the command exits 1 and writes no fresh receipt. It still reports known failures. Fix them and restore the unscored checks before sharing. Review the receipt’s four public fields (schema, tested revision, passed cases and failed cases), then commit only the receipt to share those counts.

```sh
git add -- .tokensand/starter-check.json
git commit --only -m "Record starter check" -- .tokensand/starter-check.json
git push
```

GitHub validates the revision and shows the author-reported counts. Private test output stays on your machine. After another code change or rebase, record a fresh result. When a case fails, the PR summary gives reviewers a command to reproduce it in a trusted checkout of the evaluated revision. This starter checks the candidate only. For SDK baseline comparisons, see the [integration guide](https://tokensand.com/docs/api#observe-workflow).

### Try a partner challenge in your repository

Run this in your checkout. For Claude Code, replace `.agents/` with `.claude/`. It downloads the synthetic cases for the Tinybird practice challenge the first time. The cases cover late events, duplicate deliveries, and latency reporting.

```sh
(test -e release-telemetry-v1.mjs || curl -fsSL --remove-on-error -o release-telemetry-v1.mjs https://tokensand.com/agent-pack/release-telemetry-v1.mjs) &&
node .agents/skills/tokensand-agent-pack/scripts/check_workflow.mjs --offline-workflow ./release-telemetry-v1.mjs
```

The example has three failing cases. Connect the candidate to your app’s reporting function, then rerun. The check runs locally without a Tinybird account. [Challenge and partner docs](https://tokensand.com/challenges#idea-partner-tinybird-agent-telemetry).

### Check an agent’s memory after a correction

This [offline Cognee challenge example](examples/memory-refresh-v1.mjs) uses synthetic notes. From your app repository, download it into a new directory and run it with Node 20.19 or later.

```sh
mkdir tokensand-memory-example &&
curl -fsSL --remove-on-error -o tokensand-memory-example/memory-refresh-v1.mjs https://raw.githubusercontent.com/giolux1235/tokensand-agent-pack/main/examples/memory-refresh-v1.mjs &&
npx --yes https://github.com/giolux1235/tokensand-agent-pack/releases/download/workflow-check-0.1.31/tokensand-workflow-check-0.1.31.tgz --offline-workflow ./tokensand-memory-example/memory-refresh-v1.mjs --compare-baseline --case corrected-fact
```

The first run flags `current_answer` on all three trials of `corrected-fact` because the lookup returns the old room. Replace `recall` with your app’s local memory lookup, keep the expectations, and rerun the `npx` line. The example needs no account and makes no Cognee calls.

## Connect Cursor or access saved work

Install the Cursor plugin, reload Cursor and ask Tokens& to check your change. The plugin includes the workflow skill and MCP. [Connect your agent](https://tokensand.com/agents/install?mode=developer)

Public tool lookup works without signing in. Private saved projects require a scoped `DAI_TOKEN`. Use the published archive for the MCP server version listed in the live manifest. [Manual Cursor setup](plugins/tokensand-agent-pack/README.md) · [Live manifest](https://tokensand.com/.well-known/tokensand-agent-pack.json) · [Credentials](https://tokensand.com/auth.md)

## What it does

- Find a missing tool and its docs without requiring a new stack.
- Check offers and eligibility; lookup does not redeem credits.
- Read an exact saved Build Packet after sign-in. Public project proof is optional.
- Read authorized enterprise context separately; sample briefs do not establish live customer outcomes.

## For DevRel teams

Tokens& combines a [developer GTM platform](https://tokensand.com/platform) with managed workshops, hackathons and builder programmes. Use a concrete product task as the starting point, then measure first successful use and repeat use separately from registrations or submissions.

The [Loop Engineering Hackathon gallery](https://loop-engineering-hackathon.devpost.com/project-gallery) lists **65 project submissions** (checked October 7, 2026). Explore the [Tokens&-hosted event](https://luma.com/loophack) and an [inspectable project submission](https://devpost.com/software/vigil-r1bpqc). Project descriptions are participant reports; these artifacts do not establish independently verified product usage, retention or sponsor ROI.

## Maintaining this package

Run `node --test tests/starter-release.test.mjs` before releasing a new checker. It checks the archive used by the agent instructions, this guide and the PR workflow.

The reviewed source is `plugins/tokensand-cursor-plugin` in the private application repository. Sync the MCP configuration and skill after verifying the live package manifest and an isolated public MCP replay. Preserve this repository's marketplace path and license. Update the plugin version so installed clients can detect the release. Source changes alone do not refresh an installed client.
