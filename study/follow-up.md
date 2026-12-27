# Planned follow-up on the development measurements

The G0 replay is already running. At this writing nine results had been seen (T03, T05, T06, T09, T10, T13, T14, T15, T18) and the spillway case had no replay grade. This is an exploratory sensitivity check selected after examining the original scores.

1. Keep all original grades in the table. Compare the G0 fixed artifacts under the local Qwen3.5 4B judge to the original Q0 on all 29 tasks, then omit each task in turn. The original Q0 lead is fragile. If the common-judge result stays positive when T08 is omitted, the T08 sign reversal fails to replicate. If Q0 trails in the full comparison, even its original overall lead fails to replicate.
2. Regrade both fixed Qwen answers to T08 once each. Do not redraw samples to improve a score. Show the three models' original and replayed T08 values and the effect of substituting these repeated grades. Report the spread even if a ranking becomes more convenient. This varies grading only, with no information about variation across maker seeds.
3. For the 14 budget pairs, use the eleven checks-only tasks' original scores, then replay the three rubric tasks (T09, T13, T18) in both short runs with the same Qwen judge. Compare these with G0's common-judge replay and Q0's first Qwen grade for those tasks. Show the original plot as well. If either short rubric average reaches or exceeds the corresponding full mean, the statement about both improving is specific to the initial grades.
4. Check a rival explanation of the timing mismatch. Reverse all links globally and compare the mismatch count. Count early links within and between work areas separately. Do not reverse selected links to explain away the discrepancy.

## Additional check after seeing T19

The first G0 replay of T19 differed from its original grade by 0.732. After that result, while the first replay of T08 was still pending, I added two more Qwen grades on each of these two fixed G0 outputs. Show all three same-judge grades per output. Vary one grade at a time against the complete G0 replay, leaving the other 28 untouched. This is an exploratory range on two selected tasks. It cannot estimate overall judge variance, cannot separate model choice from sampling in the original grades and will never be used to select a reported run.
