# Rechecking the Caliper results

A construction program produced a schedule in which every activity's duration agrees with its own dates. All 42 crane-hour subtotals add up. But along 112 of the 308 links, the successor finishes before its predecessor even begins. The [schedule audit](schedule.py) uses only the files delivered by the agent. The [second implementation](verify_schedule.py) checks the scheduling logic using a separate graph algorithm. The [daily audit](capacity.py) finds that this nine-day plan requires at least 52 days when one crane and eight crews are available.

## Start here

Use a full clone with tags. From its root, run these commands with Python 3.12 on Linux. They read the supplied results, work offline and do not run code from the exported answers.

```sh
set -eu
python3 -I study/scorecard.py
python3 -I study/interfaces.py
python3 -I study/structural.py
python3 -I study/schedule.py
python3 -I study/capacity.py --self-test
python3 -I study/capacity.py
python3 -I study/verify_schedule.py --self-test
python3 -I study/schedule.py --graph | python3 -I study/verify_schedule.py
for script in moves anchors_check
do
  python3 -I study/$script.py --self-test
  python3 -I study/schedule.py --graph | python3 -I study/$script.py
done
```

| Question | Evidence |
|---|---|
| Where does the agent spend the last build? | [Decision diagram](figures/01-architecture.png) |
| What did a bigger budget buy? | [Scores and actual token counts](figures/02-cost.png) |
| Which programs ran, exported a file and earned credit? | [All 29 tasks](figures/03-outcomes.png) |
| How did granularity change an error check? | [Synthetic quantity errors](figures/04-counts.png) |
| How far did the routing program get? | [Two runs and an illustrative duct](figures/05-routing.png) |
| What would the recorded dependencies imply? | [Dates for an 18-activity chain](figures/06-schedule.png) |
| Which starts can a feasible schedule keep? | [Dates retained at 24 days and later](figures/07-starts.png) |
| Can a regrade change the model ordering? | [Same G0 files, common judge](figures/08-grades.png) |
| What fits under both daily limits? | [Daily demand and 52-day example](figures/09-capacity.png) |

## Scope of the measurements

[trials.csv](trials.csv) is the input to the scorecard. Each row is a measured development task. T01 through T29 refer to the task IDs in ascending lexical order in [the kit's public list](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/eval/dev_set.yaml). We use 12 tasks graded by checks, three by checks plus a judge, and 14 by rubric. "File" combines the first two groups. "Memo" in the scorecard means a rubric task. A rubric task can also have files.

| Row label | Generation code | Local model | Tasks |
|---|---|---|---:|
| G0 | `study/g0` | Gemma 4 26B A4B IT, Q4_K_S | 29 |
| Q0 | `study/g0` with Qwen configuration | Qwen3.5 4B, Q4_K_M | 29 |
| Q1 | `study/q1` | Qwen3.5 4B, Q4_K_M | 29 |
| G-short and Q-short | `study/g-short` and `study/q-short` | Gemma and Qwen | 14 and 26 |
| G-bare and Q-bare | `study/g-bare` and `study/q-bare` | Gemma and Qwen | 4 each |

The Python files in G0 and Q0 were identical. To recreate Q0, use G0 and substitute `submission.yaml` from `study/q1`, renaming the entry to `caliper-baseq` and pointing the local endpoint at your own server. For local runs, follow the [kit model guide](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/docs/models.md). Use your own server address when running the local experiments. Never commit credentials.

Q1 added focused line repair, more checks and a possible review in place of build four. Its additional source selection step in `folio.py` only runs under the Neon profile. The current version, tagged `study/g2` in its local configuration, adds a record of the original files, a further delivery check, a new excerpt ranking rule and Python stub detection. It calls for independent tests of relationships across rows. The entry uses the same agent code with the sponsored Gemini 4 Neon profile. No development scores in this table are for Neon.

Each row follows the kit's recorded trial. For G0 we took the run named by the full local export. This excludes two superseded trials. We never choose a row by its reward. For budget comparisons we intersect the tasks with scores in both short runs. The additional twelve Q-short rows remain in the CSV. All four index controls occur in both short runs. A single sample per condition is a measurement, with no estimate of seed variance.

- The short setting changed the work budget together with production timing and reminders. Its soft limits were 4,200 generated tokens, 12 actions, 720 seconds and two program requests. Full limits were 28,600 tokens, 42 actions, 1,510 seconds and four program requests. A request, batch or closing response can run over. Local server load varied. Tokenizers also differ.
- The bare control removes the initial project scan by replacing one call with a no-op. The language model retains its normal file tools. These paired tasks use checks, so a change in judge cannot explain their flat scores.
- G0 includes local Gemma and Qwen judges and recovered grades. Initial short-run records use a local Gemma judge. Q0 and Q1 used Qwen3.5 4B as both generator and judge, served locally by llama.cpp with reasoning disabled. No frontier judge was used. A model may favor its own outputs. A repeat grade reuses the delivered files and final message without giving the maker another turn.
- The sensitivity calculation removes every one-task and two-task combination in turn. It tests the dependence of a difference on particular tasks. It does not produce confidence intervals.

### What the regrade did

I used the kit’s artifact replay on all 29 G0 deliveries, including the four kept private. Judge-dependent tasks used Qwen3.5 4B. Twelve checks-only grades stayed fixed. Ten rubric grades changed. The mean increased by 0.025573. The change of 0.731707 on T19 alone contributes 0.025231 to the mean. The Q0 minus G0 gap was +0.008040 before regrading, −0.017533 after, and +0.007973 in the sensitivity calculation omitting T19 from both regraded G0 and the original Q0. Thus Q0’s initial lead did not survive the common judge comparison. The [follow-up note](follow-up.md) records which checks I planned before the first T08 replay was available.

The scorecard uses the precise scalar rewards in the kit’s per-trial result files. The extraction checked each replay against the six-decimal summary, with a tolerance of 0.00000051. Comparing a rounded replay with a full-precision original can convert ties to wins or losses. A replay is conditional on a fixed answer. Differences can reflect sampling as well as the choice of model, the local serving configuration and the verifier environment.

Under a single repeat of T08, Q0 fell from 0.621622 to 0.162162 and Q1 from 0.162162 to 0.135135. Replacing just this task changes Q1 minus Q0 from −0.000779 to +0.014133. Without T08, the original difference is +0.015603. Replacing Q0’s T08 as well as using the full G0 replay changes the Q0 minus G0 gap to −0.033377.

I repeated the Qwen grading twice more on two selected G0 answers. The three T08 grades were 0.243243, 0.243243 and 0.189189. Replacing just this grade in the complete replay keeps Q0 behind G0 by 0.017533, 0.017533 and 0.015669. T19 scored 0.731707, 0.012195 and 0.000000. Replacing T19 alone gives Q0 minus G0 gaps of −0.017533, +0.007277 and +0.007698. These are alternative calculations, each leaving 28 answers fixed. Substituting the repeat Q0 grade of 0.162162 on T08 as well gives differences of −0.033377, −0.008566 and −0.008146. Thus the reversals above depend on which of two Q0 grades we take on T08. The plotted mean uses the first complete replay. The two selected cases cannot provide an estimate of variance across all tasks.

### Budget comparison

On the 11 common checks-only tasks, build requests rose from 20 to 43 for Gemma and from 11 to 38 for Qwen. Tasks with at least one successful exit rose from two to seven and from zero to four. For Gemma, two short deliveries and ten full deliveries had nonempty exports. Short-run metadata for T24 were unavailable. For Qwen, those counts were zero and two. T21 under Q0 was the only positive score among these 44 trials.

Q-short ran on twelve more tasks than G-short. All twelve earned zero. They are in the trial table and excluded from the fourteen matched pairs.

For T09, T13 and T18, both short runs received three zeroes on artifact replay with a Qwen judge. The original short means were 0.004808 and 0.017316. Full-run means with the same judge model were 0.021739 for G0 (T09 supplied all the credit) and 0.025974 for Q0 (T18 supplied all the credit). The direction survived, with large uncertainty about the size. The [cost plot](figures/02-cost.png) retains the original grades. See the output of `budgets()` in the scorecard for both comparisons.

## What to count

| Fields | Definition |
|---|---|
| `reward`, `replay`, `replay2`, `replay3` | Original local score, Qwen replay and two additional repeat grades for two selected cases. See [the exploratory follow-up plan](follow-up.md). Empty cells mean no repeat grade in the table. |
| `prompt`, `cached`, `generated` | Kit input, cached input and output token totals for the maker. Cached input is part of the reported input. |
| `requests`, `seconds` | Allowed POST requests to the maker's sole model endpoint, including retries, and elapsed agent execution time excluding the verifier. |
| `needs_message` | Public task flag for a final message. |
| `files`, `nonempty` | Number of files under the kit export's `files/` and whether any had positive length. Blank means export metadata was unavailable. Zero is observed. |
| `tools`, `passes`, `context_trims`, `project_index` | Logged tool requests, production passes, context compactions and index activations. Internal file probes can make additional task-container calls. |
| `parse_count`, `successful_exits`, `saw_output` | Number of passes with a parsed program, a zero exit, and a report containing a byte count. A report can reflect prior work. |
| `review_events` | Count of logged fourth-build substitutions. Ordinary model checks can also happen outside this branch. |
| `actions`, `chars` | Selected events in order and visible character counts of the production responses. These counts exclude hidden reasoning. |
| `repairs` | In order, each proposed patch was declined (`rejected`), applied without a zero exit (`no`), or applied with a zero exit (`yes`). Production events reflect the state after any line repair. |

The event codes are `I` for an active index, `C` for compaction, `B` for shell, `R` and `W` for file tools, `F` and `M` for discovery and invocation of MCP tools, and `T` for other tools. In a production event such as `P-Y`, the positions mean parsed or unparsed (P or S), a zero exit recorded or absent (+ or −), and a reported byte count or none (Y or N). A minus can mean the program never ran. These counters cannot recover the content of an action or explain the grader's decision.

## What is in the entry

The public [artifacts](../artifacts/) are one G0 export covering 25 tasks. The files and task records match the kit's original exports. The [kit exporter](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/kit/export.py) collected the original trial directories. Four exports containing application state (T01, T22, T23 and T28) were excluded in full. Optional trajectories are omitted under the [organizers' instructions](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/767407). The initial G0 mean over 29 was 0.028200, or 0.019049 counting the exclusions as zero. Official regrading can change these numbers.

The bundle preserves the two programs in the routing comparison and the exact schedule shown here. It is separate from subsequent iterations. In particular, 13 Q0 and 14 Q1 file tasks delivered no changed files. The kit measured all 29 trials of each but refused those incomplete exports as entries. The study keeps their failures. There is no task-by-task mixture of models in the submitted files. See the [guidance on partial entries](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/771070).

## Reproduce the decisions

The [main README](../README.md) covers the core tests and excerpt controls. These follow-ups use the same dependencies and the published history.

```sh
set -eu
d=$(mktemp -d)
git show study/q1:docket.py > "$d/earlier.py"
uv run --no-project --python 3.12 --with-requirements requirements.txt \
  --with pillow --with pymupdf python checks/split_check.py "$d/earlier.py"
uv run --no-project --python 3.12 --with-requirements requirements.txt \
  --with pillow --with pymupdf python study/compare_handoff.py
```

The 42 fictional file sets were written independently of the implementation. The test holds the state after the third production pass fixed, with a parsed program and a zero exit. It runs the actual branch selector on Q1, then Q1 with only the newer inspection module, then the current harness. A switch to review leaves the normal tools available. The first two configurations sent 14 of 21 unfinished and 18 of 21 usable deliveries to review. The current one sent 13 and 16. It retained a repair for a stale note at the cost of retaining it for two already correct outputs. Changing only the inspection module left all 42 decisions unchanged.

## Audit boundaries

The schedule audit compares the agent's own files to each other. Matching crane-hour sums cannot establish that a crane is available or adequate. The 24-day bound assumes a common calendar, positive durations, unlimited resources and zero-lag finish-to-start links. Each activity starts at the maximum earliest finish of its predecessors, or zero if none. Equal finish times use the first row in the export for the plotted witness. A different relationship or an allowed lead needs a new calculation. See [GAO Schedule Assessment Guide, Best Practice 2, p. 28](https://www.gao.gov/assets/gao-16-89g.pdf#page=42).

### How many original starts can a feasible schedule keep?

[Figure 7](figures/07-starts.png) allows the starts to change, fixes every duration and precedence link, and maximizes how many original starts stay the same. Days are integer boundaries. A task with start 6 and finish 8 occupies [6, 8). Successors may begin at 8.

1. Under a hypothetical 24-day limit, compute earliest starts forward and latest starts backward. The original starts of 232 activities are earlier than their earliest starts. Another 28 are later than their latest starts.
2. Of 34 remaining activities, seven disjoint pairs have incompatible dates. In each pair, keeping the first at 3 would force the second to start at 8 or later. It is dated 7. At least seven additional dates must move.
3. [moves.py](moves.py) fits a feasible schedule changing exactly 232 + 28 + 7 = **267 starts**. A node represents a claim that an activity starts on or after a given day. Large-capacity arcs impose the dependencies and order these claims. Two unit arcs charge one for starting either earlier or later than planned. A minimum cut gives the plan. The script checks every edge and date in the result. Greedily selecting disjoint conflicts happens to reach the bound here and need not do so in general.
4. With the deadline removed, 232 starts remain too early, and 20 additional disjoint conflicts make **252 changes** necessary and sufficient. The solver uses a 32-day calendar. The latest original start is 8. For any feasible subset of retained dates, scheduling the rest as soon as possible finishes within 8 plus the longest chain length.

[anchors_check.py](anchors_check.py) takes a separate route. It finds an upper bound on the number of compatible original dates using chains of conflicting pairs, then constructs and checks a schedule attaining it. Both scripts read the same extracted rows. A shared extraction error could affect both checks. The two counts are conditional on the exported durations and the interpretation of the links. They do not prescribe a real construction sequence.

### Crane and crew limits

I checked the T16 development task’s own files after the run. TWP-09 revision C, §§3, 7.2 and 8.1–8.2 give the schedule convention and limits. The 250-day completion date applies to the whole package. The 24-day target above is a separate experiment.

[capacity.py](capacity.py) reads the exported ZIP through [schedule.py](schedule.py). Each of the 294 activities has its issued duration, crane hours, zone, level, type and predecessors. The 308 links also agree with the separate precedence index. To check those statements against your own licensed copy, pass the directory containing the unpacked project files. No kit data files are distributed with the script.

```sh
python3 -I study/capacity.py --issued /path/to/frame-extension-method/environment
```

**What the tool returned.** The private run record shows a read of `instruction_to_engineer.md` at step 6 and a shell command on `activity_list.csv` at step 9. All four generated programs parsed. Build two failed at step 24 with a string index out of range. The other three exited successfully. These observations are from the run, separate from the calculations on the exported files.

Between builds one and two, the agent requested the whole temporary works procedure. Step 19 logged the full 12,523-character result including status. Local tool handling keeps the first 4,066 and last 2,034 characters around a cut marker. On this result §3.1 survives, while §§8.1 and 8.2 are entirely within the omitted interval. A check of only the logged result would miss this loss. The command above replays both cuts from the project file. With the 12,500-character allowance in the Neon profile, all three clauses survive. Other sources or later context compactions can change what the agent knows. This test holds the tool result fixed and does not establish that a longer excerpt would fix the schedule.

**Reproducing the mistake.** In each of the 42 zone and level combinations, sort the seven activity codes alphabetically. Start at day zero and add the durations, without gaps. This recreates all 294 start and finish pairs. In particular POUR precedes RBAR, although the issued link requires the opposite. The pattern identifies a way to reproduce the dates. The agent's choice of algorithm cannot be inferred from that pattern alone.

**Counting by day.** I assume one crew per activity, uninterrupted work on consecutive working days and uniform crane use. The finish day is excluded. Divide the fixed crane demand evenly across the working days. The resulting [daily loads](figures/09-capacity.png) reach 117 hours and 42 crews. All nine days exceed both caps. The calculation uses fractions, including for multi-day jobs.

**Why 51 days fail.** The total of 500.55 crane hours already rules out 50 days at ten hours per day. Suppose 51 days suffice. Number them 1 to 51 for this argument. The first 49 days can supply 490 hours. For an activity-day to fall on day 50 or 51, at most one day can remain in that activity and its longest following chain combined. Compute this chain by a reverse pass over all 308 links. The 28 eligible activity-days form an overestimate. Some combinations may be impossible. Eight crews can work at most sixteen of them over two days. The sixteen heaviest use 9.26 hours. Hence even an optimistic bound supplies 499.26 hours, a shortfall of 1.29.

**A matching upper bound.** [start-days.csv](start-days.csv) is a certificate for this calculation only. Row 1 denotes the first data row of the exported sequence. Days start at zero as in the export. I found a 53-day candidate with OR-Tools CP-SAT 9.15, shortened it, then moved jobs and their dependent neighbours to eliminate daily overloads. The resulting 52-day example is checked directly with the Python standard library. The check reconstructs every interval from the original durations. It checks every dependency, both caps on every day and one level at a time in each zone. Seven starts remain unchanged in this example. I did not optimize that count. No search software, randomness or trust in a solver status is needed to verify the bound.

This proves the minimum only for fixed durations, finish-to-start precedence, daily crew and crane caps, a common calendar and sequential levels within a zone. The same bound holds if the last restriction is relaxed. Strength gain, workspace, stock, access and other site requirements remain outside the calculation. The certificate is a post-run audit. Caliper never reads it and it is absent from the benchmark answers.

### Routing and inspection

[structural.py](structural.py) runs the G0 and current inspectors in separate Python processes. The kit’s 15 file-task exports are held fixed. Only T05 moved from “structure” to “inspect”. T03 remained partial. T24 failed both probes. Twelve cases retained “structure”, of which only T16 received nonzero credit. The inspector flags cases for the model to revisit. Only the benchmark determines credit.

The routing audit compiles two answers without executing them and locates each longest top-level function. A final `pass` is evidence for a closer look. It does not prove what paths a program takes. The routing sketch uses invented dimensions. For the distinction between physical intersections and access clearances, see [GSA BIM Guide Series 07, §3.3.2](https://www.gsa.gov/system/files/BIM_Guide_07_v_1.pdf#page=41).

Codex assisted with implementation, measurements and writing. Claude Opus 5.6 contributed separate synthetic tests and the independent schedule and date verifiers. Opus also reviewed the logic of the two-day bound using aggregate numbers. The synthetic tests use no development project files.
