# Caliper

Caliper is an agent for [Physical-Engineering’s Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam). It separates writing a deliverable from checking it against the project. A script can run successfully four times and still leave a drawing uncounted.

## Follow a task

1. `serve.py` accepts one task over the PLE WebSocket. `harness.py` selects the model budget. Each task has a fresh ledger.
2. `docket.py` and `survey.py` locate sources. `read_detail` asks the same model about one page or crop. `folio.py` keeps passages and previous code available across turns.
3. `workshop.py` runs generated Python in the task environment. `rework.py` permits bounded edits near a failing line and checks syntax before a retry.
4. After three builds, if the latest program exits successfully and all plain named outputs reopen cleanly, Caliper redirects the fourth build to an independent check. The agent can still repair errors.
5. The agent hands off through the channel specified in the brief. Only the evaluator assigns a score.

### What the tools can establish

- `crosscheck` compares physical quantities in compatible units with a caller-specified tolerance.
- `reconcile` compares decimal sums or counts in two CSV or TSV extracts by revision, sheet, zone, item and unit, or any chosen key. An independent register can catch missing groups. An omission inside a covered group can still escape detection.
- `inspect_outputs` checks file structure. With PyMuPDF, it also renders up to five PDF pages to flag uniform pages or clipped text. These checks cannot establish engineering correctness.

## Run the local checks

In a Linux shell at the repository root, run the synthetic checks with [uv](https://docs.astral.sh/uv/). They use temporary inputs and a mock model endpoint. They require no project files or credentials.

```sh
set -eu
unset MODEL_NAME MODEL_API_KEY MODEL_PROXY_KEY
for t in contract folio_check dispatch_check review_check sheet_check print_check \
         coverage_control quantity_control repair_check focus_check
do
  uv run --no-project --python 3.12 --with-requirements requirements.txt \
    --with pillow --with pymupdf python "checks/$t.py"
done
```

`quantity_control` and `coverage_control` each mutate 100 artificial schedules after extraction. `print_check` covers clipped and invisible text. `review_check` includes an incorrect but well-formed amount.

## Run the competition kit

Place [the kit](https://github.com/google-research/ple/tree/5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2) in `ple` next to `caliper-ple`. Use Docker on Linux or WSL 2. Configure the [model endpoint](https://github.com/google-research/ple/tree/5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2/docs/models.md) in the kit environment. Keep secrets, project data and trajectories out of this repository.

```sh
cd ple
uv run python -m kit artifacts ../caliper-ple
uv run python -m kit check ../caliper-ple --cancel-test
```

For a new [dev run](https://github.com/google-research/ple/tree/5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2/eval/README.md), use a separate working copy. `eval/run.py` exports to the entry unless you specify `--no-export`. Your inference provider may charge for requests.

## Versions and measurements

The target is `google-cloud/gemini-4-neon` with high reasoning effort. Soft limits are 84 actions, 114,688 generated tokens and 135 minutes. A completion, tool batch or closing answer can exceed a soft limit.

The kit exported the development files from [this earlier version](https://github.com/kuma0128/caliper-ple/tree/640e54594a43bc70b3db8e8c3171a17171565c7a) using local Gemma 4 26B A4B IT (Q4_K_S) for generation and judging. The [version policy](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/761330) permits a different final model and harness. The new version adds source selection, line repairs, page reading, table reconciliation and conditional review. The dev scores measure the earlier version. Ungraded trajectories are excluded per [organizer guidance](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/767407).

## License

Apache-2.0 for code. `serve.py` adapts the [Google PLE sample](https://github.com/google-research/ple/tree/5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2/sample_submissions/local-model). `taskbridge.py` retains its original notice. Dataset terms apply separately.
