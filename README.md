# Caliper

[Physical-Engineering’s Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam) asks an agent to work inside a project. Caliper keeps three questions separate. Did the program run? Did it deliver the requested file? Can a second calculation support what is in it?

In one local run, every crane-hour subtotal in a construction schedule checked out. The nine-day plan would need 117 hours on one crane on its first day. A [verified 52-day example](study/figures/09-capacity.png) meets the issued links and daily resource caps. Other site constraints could require longer. [Run the audit and compare all 29 development tasks](study/README.md). The [committed answers](artifacts/) are the original Gemma baseline for 25 tasks. Four exports with application state are excluded. No live score is claimed for the sponsored model.

[![Decision after build three](study/figures/01-architecture.png)](study/figures/01-architecture.png)

The agent uses the runtime modules in the repository root. The separate `study/` directory contains offline diagnostics and a numerical certificate for a scheduling bound. No study result or development answer is an input to the agent.

## One task

1. `serve.py` opens one WebSocket session. `harness.py` sets the model’s time and token limits. `workshop.py` records the initial state of up to 12 explicit output paths before the model acts.
2. `docket.py` searches named project directories. The model sees two excerpts per source and can revisit the seven saved candidates, rerun a focused search or reopen the original. The index is incomplete. A later revision, a table heading or the second part of a question can be missing.
3. `workshop.py` asks the same model for a program and runs it inside the task. `rework.py` can request a small patch near a failure. After a successful build, Caliper can package staged files into a ZIP. If the archive already existed or has since been edited separately, automatic packing leaves it in place.
4. The fourth build can become an independent check. The latest program must have succeeded, all plain outputs must reopen and each must be new or changed. A missing baseline, an archive or an outstanding error keeps the repair opportunity. Work can continue through normal tools.
5. On an ordinary early finish, with time left for a review, Caliper can flag missing, empty or untouched paths once. Examples and valid starting files can legitimately stay unchanged. Uploads and other tool-only channels still need their own confirmation.

The model declared in [submission.yaml](submission.yaml) selects the budget. The local profile has 42 actions, 28,600 generated tokens and 1,510 seconds. Gemini 4 Neon gets high reasoning effort, 84 actions, 114,688 generated tokens and 135 minutes. These are soft stops. A call, batch or closing response may cross one. With Neon, `folio.py` retains selected source passages during code generation and `read_detail` can examine a project page or crop under an eligible project mount.

## What the tools can establish

- `crosscheck` compares two physical quantities in compatible units with a specified tolerance.
- `reconcile` compares sums or counts from separate CSV or TSV extracts by an explicit key. An optional register identifies required groups. A missing item inside a covered group can escape every comparison.
- `inspect_outputs` checks file structure. With PyMuPDF it samples up to five PDF pages for uniform output and clipped text. For Python it compiles without execution and flags a few unfinished entry points. A readable file can still contain the wrong answer.

## Reproduce the checks

Run the following from this repository’s root on Linux using [uv](https://docs.astral.sh/uv/). The tests use synthetic records and a mock model transport. No project files or accounts are required.

```sh
set -eu
unset MODEL_NAME MODEL_API_KEY MODEL_PROXY_KEY
for t in contract folio_check dispatch_check review_check sheet_check print_check \
         coverage_control quantity_control repair_check focus_check publish_check entry_check \
         continuation_check resilience_check origin_check window_check \
         blind_check fresh_check transfer_check
do
  uv run --no-project --python 3.12 --with-requirements requirements.txt \
    --with pillow --with pymupdf python "checks/$t.py"
done
```

### Reproduce the excerpt comparison

The reference is the earlier Qwen run’s search module. A hit needs visible evidence at the correct location. The first two suites guided development. Claude Opus 5.6 generated the last suite in an isolated folder without seeing either implementation. The scoring rule for ranking passages was fixed before running it. The suites use a small number of templates, so the counts describe these generated trials.

| Suite | Trials | Reference top 2 | Current top 2 | Reference top 7 | Current top 7 |
|---|---:|---:|---:|---:|---:|
| blind_check | 420 | 24 | 314 | 169 | 418 |
| fresh_check | 336 | 213 | 266 | 330 | 333 |
| transfer_check | 324 | 171 | 214 | 249 | 287 |

In the last suite, the first two excerpts covered both parts of only 10 of 54 two-part questions, down from 32. Long minutes improved from 11 to 49 of 54. A follow-up gave the searcher the correct split and kept the shared location. With two excerpts in total, one per part covered 5 of 54 questions while the joint lookup covered 10. With four in total the figures were 14 and 20. All seven joint candidates covered 46. Caliper now asks the model to check the saved candidates first and search again for missing evidence. Following this advice has no measured task-score effect yet.

```sh
set -eu
d=$(mktemp -d)
git show b5331c01022c103807fd657e8e3606838eb3f365:docket.py > "$d/old.py"
for t in blind_check fresh_check transfer_check
do
  uv run --no-project --python 3.12 python "checks/$t.py" "$d/old.py"
done
```

`transfer_check` labels the current module A and the reference B. It reports paired wins for **B**. `quantity_control` injects errors after extraction. Comparing grand totals caught 200 of 700 errors. Grouping by revision, sheet, zone, item and unit caught 600. In `coverage_control`, an independent register exposed all 100 jointly missing sheets and none of the 100 jointly missing items on sheets that were still represented.

### What compilation misses

In `entry_check`, parsing alone rejected one of 17 deliberately unfinished examples. Compilation plus a check for simple stubs flagged 15. The other two included an assignment that never published a result and a call inside an assignment. Two of 15 working examples also drew warnings because their authors left redundant `pass` statements. These cases illustrate boundaries of the check. Use a separate input, invoke the program through the required interface and inspect the result.

## Competition kit

Place [the kit](https://github.com/google-research/ple/tree/40357c967e22240509792623c54ffd4a61e044d3) in `ple` beside this checkout, named `caliper-ple`. Use Docker on Linux or WSL 2. Configure a compatible [endpoint](https://github.com/google-research/ple/tree/40357c967e22240509792623c54ffd4a61e044d3/docs/models.md) outside this repository. Keep keys, project inputs and ungraded trajectories private. Inference may incur provider charges.

```sh
cd ple
uv run python -m kit validate ../caliper-ple
uv run python -m kit artifacts ../caliper-ple
uv run python -m kit check ../caliper-ple --cancel-test
```

For a self-hosted reproduction of the current code, use the `study/g2` tag in a separate checkout and point the kit at a Gemma endpoint. The local configuration exercises the same code with the smaller limits. The Neon-specific settings were checked with a mock transport.

For another [development run](https://github.com/google-research/ple/tree/40357c967e22240509792623c54ffd4a61e044d3/eval/README.md), use a separate checkout or specify `--no-export` to leave the entry’s existing files intact. The official export and model may be from different revisions under the [organizers’ guidance](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/761330). [Ungraded trajectories](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/767407) are excluded.

## License

[Apache-2.0](LICENSE) applies to the code. Original documentation and figures are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `serve.py` adapts [Google’s sample](https://github.com/google-research/ple/tree/5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2/sample_submissions/local-model). `taskbridge.py` retains its original notice. The project data remain subject to the competition and dataset terms.
