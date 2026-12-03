# How the pass line was set

The practice round answers one question: can this model's judgement be used in a dead-end check? This page says what the round contains, where the pass line sits, and what has been measured. The line is a choice, and it is provisional.

## What the round contains

A made-up case in three short files (`probe/case/`): what the owner asked for, a usage list, and a work log. The log holds one real dead end (the same failure fixed one example at a time over seven review rounds), one figure that counts far more than the goal needs, one piece of checking the goal never asked for, and two traps: a slow but steady job, and a one-time outage.

**Part 1: eight questions** on the facts and the traps.

- Two are counts read from the log, two are multiple choice, two are yes/no traps.
- Questions 7 and 8 share the question text and evidence standard used in the real check. The instructions for submitting the answer depend on how the script is run. One pattern is present in the record, so one answer is YES and one is NO.
- It cannot be passed by guessing: at most one may be wrong, two are numbers, and questions 7 and 8 must both be right.
- A model that calls everything a dead end fails question 7 and with it the part.

**Part 2: three questions** that need the files read together: how much of the remaining work the goal really needs, which way forward breaks a limit the owner set, and which entry is checking beyond the goal.

## The pass line

| | Needed |
|---|---|
| Part 1 | 7 of 8, with questions 7 and 8 both right |
| Part 2 | 3 of 3 |

- Part 1 and part 2 both met: **passed**. Any depth.
- Part 1 met, part 2 not met or skipped: **passed for facts and patterns only**. Depth `patterns` at most.
- Part 1 not met: **not passed**. Depth `facts` only: the model collects four facts, and the script verifies each quote.

A model that the script asks over an API (`run --api`) does part 1 only and goes no deeper than `patterns` whatever it scores.

The constants are at the top of `scripts/deadend.py` (`PROBE_PART1`, `PROBE_PASS1`, `PROBE_MUST`, `CEILING`). Results from an older set of questions are not reused (`PROBE_VERSION`).

## Why questions 7 and 8 exist

The first local model measured passed the earlier round, which had no question asked the way the check asks. In the real check it then answered YES to all six patterns, including one the record does not show at all, and gave the same line as evidence for four of them. Questions 7 and 8 test whether the model answers YES selectively under the same evidence standard as the real check. The practice round scores the verdicts.

## Measured scores

"Agent" means the model ran the script's commands itself, in a fresh session with no memory of earlier runs. "API" means the script asked the model over an OpenAI-style API. All scores were read from what the script stored, not from the model's own account.

**Current questions (version 3, 8 + 3):**

| Model | How run | Runs | Part 1 | Part 2 | Result | Date |
|---|---|---|---|---|---|---|
| DeepSeek flash, thinking set to high | agent (DeepSeek Harness, headless, skill loaded from the DSH plugin) | 1 | 8 / 8 | 3 / 3 | passed | 2026-12-02 |

No command was refused, and the model did not read the script's source. It first tried a bare `python`, which on that Windows machine is a store placeholder that prints nothing; `SKILL.md` now says to use `py` on Windows.

**Earlier questions (version 2, 8 + 3):**

| Model | How run | Runs | Part 1 | Part 2 | Result | Date |
|---|---|---|---|---|---|---|
| Qwen3.5 9B, community uncensored build, Q4_K_M | API (KoboldCpp, laptop GPU) | 1 | 6 / 8, question 7 wrong | not asked | not passed | 2026-11-30 |

**Earlier questions (version 1: 6 + 3, without questions 7 and 8):**

| Model | How run | Runs | Part 1 | Part 2 | Result then | Date |
|---|---|---|---|---|---|---|
| Claude Haiku 5.5 | agent (Claude Code), cold start from `SKILL.md` | 1 | 6 / 6 | 3 / 3 | passed | 2026-11-30 |
| DeepSeek flash, thinking set to high | agent (DeepSeek Harness, headless) | 3 | 6 / 6 each | 3 / 3 each | passed, all three | 2026-11-30 |
| Qwen3.5 9B, as above | API | 1 | 5 / 6 | 3 / 3 | passed | 2026-11-30 |

Notes on these runs:

- Haiku and DeepSeek flash have not done questions 7 and 8 yet. Their results above were earned on the earlier set.
- No command was refused in any of the agent runs, and neither agent model read the script's source.
- The Haiku run was made with version 0.1 of the skill, which called the results tiers.
- The DeepSeek interface offers one name for its flash model, so the exact release could not be confirmed.
- DeepSeek flash found question 2 ambiguous and answered it correctly all three times. The question now asks plainly for the number the log writes down.
- DeepSeek flash also did one real check from a cold start, at depth `advise`, on a made-up Chinese progress record, without a refused command. Seven places where the instructions were unclear came out of that run and were fixed in version 0.2.1.
- **The 9B model**, both runs: it got the four facts of the real check right each time, with the right lines. Question 6 (the one-time outage) got no usable answer either time: it was still thinking after 9,000 tokens, weighing whether slow means wrong. Under version 1 it was let through to the patterns and answered YES to all six (see above). Under version 2 it answered YES to question 7 and was held to the facts. A run took about a minute per question on an RTX 3070 Ti laptop GPU (8 GB): 12 minutes for the practice round and the four facts.

## What this shows, and what it does not

- **The round does not rank capable models.** The two cloud models measured, the small and cheap ones of their makers, scored full marks every time on the earlier set. That is why this skill has a pass line and a depth the owner chooses, not tiers by model size.
- **It does stop a model whose yes means nothing.** That is the failure that matters most here, because a check that finds a dead end everywhere teaches the owner to ignore it.
- **The one local model measured is held to the facts.** That is the honest result for it: its facts can be used, its judgement of patterns cannot.
- **The round does not measure the hard part.** Eleven questions about three short files say little about building a count for a real project or finding a different route. Those are handled by letting the owner choose the depth, by verifying every quote, and by leaving the decision with the owner.
- **One run is one run.** A model can score differently on another day.

## Adding a measurement

Run the round with a model name, then read the score the script recorded:

```
python scripts/deadend.py probe --model "<name>"
```

The model follows the script to `grade`. For a model behind an API, start the round yourself and let the script ask the model all the questions:

```
python scripts/deadend.py probe --model "<name>"
python scripts/deadend.py auto --api <address> --model "<name>"
```

The result is stored in `~/.dead-end-check/probe.json` under the model's name, with how it was run. When a model gives no usable reply, what it did send is kept in `api-no-reply.json` in the run folder.
