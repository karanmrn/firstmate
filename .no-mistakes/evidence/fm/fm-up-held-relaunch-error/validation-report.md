# Held backlog refusal validation

Tested commit: `86a2c7082e803ea5f1ff670d05a8d338e848310b`.

The real `fm-spawn.sh`, `fm-control.sh`, `fm-captain-hold.sh`, `fm-afk-contract.sh`, and installed `tasks-axi` ran against a marked disposable home and synthetic local Git repositories.

All five live scenarios passed:

1. Attended dispatch refused held queued and in-flight work. External holds named ordinary unhold. Encoded captain holds displayed the decoded reason and guarded answer-and-release command.
2. An empty persisted hold reason displayed `unknown` and remained held.
3. Control relaunch against actual stopped shell endpoints on a private tmux server refused external and captain-held work. It preserved backlog bytes, task metadata, the endpoints, and uncommitted work. This proves the stopped-task relaunch path. No agent login or live replacement was needed for these refusals.
4. Away branch dispatch refused both hold kinds at the early check and after a hold appeared between reads. A transparent tasks-axi interposer applied the real concurrent hold and delegated every read to the installed CLI. The queued-only restriction remained visible.
5. Nonheld blocked and Done work remained refused. Away dispatch also refused nonheld in-flight work without describing it as held.

Focused existing regressions also exited 0: `test_away_dispatch_reports_held_rows_at_both_preflights`, `test_relaunch_reports_held_backlog_item`, and `FM_TEST_ONLY=test_housekeeping_overdue_queue_failure_resume_discards bash tests/fm-daemon.test.sh`. The first two ran through temporary copies with only their selected invocation retained. They supplement the live evidence and do not establish live status themselves. The first daemon runner also exercised six inbox-escalation variations before its selected regression and exited 0. The native selector was then run separately and exited 0.

Initial driver setup mistakes were corrected and re-driven: the relaunch process needed the private tmux socket identity, and encoded captain reasons retained TOON quotes. The `*-setup-attempt.log` files retain that history. These were fixture issues. No product repair was needed.

No complete repository test suite, linter, static analysis, build, pipeline control, push, PR update, or CI phase ran. PR attestation and conflict handling remain the outer executor's responsibility.

The product surface is a CLI. Product transcripts provide the visible evidence. This change has no rendered graphical surface requiring screenshots.

All started commands finished. The private tmux server was killed and the lab helper confirmed teardown. All transient worktree fixtures and selected-test copies were removed. The worktree is clean and the tested head is unchanged.
