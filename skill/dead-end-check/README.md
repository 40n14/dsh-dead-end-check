# dead-end-check

A way for an AI agent to step back and check its own approach: is this work stuck in a dead end, is the estimate of what is left wrong, is there a simpler way. It works with any agent that can run Python.

[中文说明](README.zh-CN.md)

## Why

Work gets stuck quietly. Each round looks reasonable: one more fix, one more review, one more test. From inside the loop nobody sees that the tenth round is the first one again, or that the "322 left" on the status line counts things nobody will ever use.

This skill came out of a real case. An agent was porting a program one missing function at a time, and told its owner that 322 functions were left. The owner asked: "Check whether you have walked into a dead end, and whether there is a simpler way." A count of what users could actually reach found about 26. One rule had gone through seven review rounds, each fixing a single example, and closed only when the rule itself was rewritten.

The lesson that shaped the skill: **measure first, conclude second.** An agent that reviews its approach from memory repeats the judgement that built the loop.

## How it works

The job is split three ways.

- **A script** (Python, standard library only) leads the steps, counts lines in the progress record, and checks that every quote the model gives really stands in the file.
- **The model** supplies the facts and the judgement, if a short practice round shows its judgement can be used.
- **The owner** decides how deep to look and whether the direction changes. The check changes nothing.

### What gets checked

Four facts, each with its source:

1. the goal, in the owner's own words
2. what one round of the work consists of
3. how many rounds there have been
4. the figure in use for "how much is left"

Then six dead-end patterns, each met in real work ([reference/patterns.md](reference/patterns.md)):

| Code | What it is |
|---|---|
| PATCHING | the same kind of problem keeps coming back; each fix handles one example |
| SERIAL | problems are met one at a time that could be listed and batched |
| OVERCHECK | checking goes deeper than the risk needs, or covers what the goal never touches |
| WRONGTOOL | a slow tool does what a person sees in minutes, or the reverse |
| DRIFT | the work aims at a different or stricter target than the owner set |
| NUMBER | the "what is left" figure counts far more than the work that remains |

There is also a list of things that look like a dead end and are not ([reference/not-a-dead-end.md](reference/not-a-dead-end.md)). Slow and steady is not stuck.

### A pass line, and a depth the owner chooses

The first version of this skill sorted models into three tiers by size. Measurement did not support that: the two models tried, both the small and cheap ones of their makers, scored full marks on the practice round every time. So there are no tiers. There is a pass line, and a depth.

**The practice round** takes two minutes: a made-up migration project with planted dead ends and traps, eleven questions. Two use the same question text and evidence standard as the real check. One calls for YES and the other for NO, so a model that says yes to everything is stopped before it judges anything. It has three results:

| Result | What the model may do |
|---|---|
| passed | everything, as deep as the owner asks |
| passed for facts and patterns only | collect the facts, answer the six pattern questions; no ways forward, no recommendation |
| not passed | collect the four facts with verified quotes; the rest is left to the owner |

**The depth** is the owner's choice, because it is a question of cost:

| `--depth` | What is done |
|---|---|
| `facts` | four facts, each with a quote from the record |
| `patterns` | plus the six pattern questions |
| `advise` (default) | plus: count the "what is left" figure again from existing data, three ways forward, one recommendation, one question for the owner |
| `deep` | plus: build a count and test it on a known case; a second reading by someone who has not seen the conclusion |

The check goes as deep as the owner asked or as the practice round allows, whichever is less, and the report says which.

During the check, keep counting scripts and results in the run folder printed by `start` and point `--saved` there. Keep copies in the project once the owner decides.

What the round contains, where the line sits and what has been measured: [reference/calibration.md](reference/calibration.md).

### What keeps a weak model from doing harm

- **The script leads.** At each step it prints one question and the exact commands to answer it.
- **Every claim about what happened needs a word-for-word quote.** The script checks the quote against the file and refuses the answer if it is not there.
- **A model that did not pass does not recommend a direction.** Its report gives the facts, and says plainly what was left out.
- **A way forward that goes against the owner's goal cannot be recommended** by any model. It stays in the report as a fallback.
- **One question for the owner,** not five.
- **Nothing changes** until the owner answers.

## Install

Copy this folder into your agent's skills directory, for example:

- Claude Code: `~/.claude/skills/dead-end-check/`
- Codex: `~/.codex/skills/dead-end-check/`
- DeepSeek Harness (DSH): `~/.dsh/skills/dead-end-check/`
- other agents that read `SKILL.md` skills: their skills folder

For an agent without skill support, put the folder anywhere and tell it: "Read `<path>/dead-end-check/SKILL.md` and follow it."

Requires Python 3.8 or newer. No packages to install.

For a small local model there is a basic edition, `dead-end-check-basic`: the same script with short instructions, built around the API mode below.

## Use

Ask your agent: "Are we stuck in a dead end here? Is there a simpler way?" Or drive it yourself:

```
python scripts/deadend.py probe                 # the practice round (the model answers)
python scripts/deadend.py start --probe <id> --topic "the importer rewrite" --record progress.md
python scripts/deadend.py next                  # show the current step again
python scripts/deadend.py back                  # take back the last answer
python scripts/deadend.py count --file progress.md --match "review"
python scripts/deadend.py report                # write report.md
```

Options for `start`: `--topic` (required), `--record <file>` (repeatable), `--probe <id>` or `--model <name>`, `--depth facts|patterns|advise|deep`, `--lang en|zh`.

`start` and `run` stop if a supplied record cannot be read. When you select a run with `--run`, use a folder under `runs` in the state folder. Follow-up commands for that run carry the same option.

### A model that cannot run commands

The script can ask the model itself, through any OpenAI-style chat API (KoboldCpp, llama.cpp, Ollama, LM Studio):

```
python scripts/deadend.py run --api http://127.0.0.1:5001/v1 --model "my-model" --topic "the importer rewrite" --record progress.md
```

It does the practice round, shows the model the record with numbered lines, asks one short question at a time and writes the report. The model cites line numbers it was shown and the report quotes those lines. A model driven this way goes no deeper than `patterns`. Add `--allow-remote` to use an address off this machine. Requests go directly to the configured address and stop at a redirect. To use an API key, pass the name of its environment variable with `--api-key-env`.

An agent with neither commands nor an API can use [reference/worksheet.md](reference/worksheet.md), the same check on paper.

State is kept in `~/.dead-end-check` (or the folder named in `DEAD_END_CHECK_HOME`). Output is UTF-8 when it goes through a pipe (the way an agent reads it) and the console's own encoding otherwise. If it still shows garbled, each step is also saved as UTF-8 in `current-step.md` in the run folder, and `DEAD_END_CHECK_ENCODING=<name>` forces an encoding.

## Privacy

The script writes only inside its state folder. For records and quote files, it checks both the given path and the resolved path and refuses names containing `secrets`, `private`, `diary` or `.env`. In API mode the record is sent to the model's address, which must be on this machine unless you say otherwise.

## Limits

- The current practice round (question set 3) has been measured once, on DeepSeek flash: full marks. On earlier sets, two cloud models scored full marks and one local model (a 9B) was held to the four facts. Details in [reference/calibration.md](reference/calibration.md).
- In API mode a record longer than about 3000 tokens is shown to the model with its middle left out. The report labels the round count as covering only the part shown. The short message points to the full report if lines were left out or a question had no usable answer.
- A quote that exists proves the words are in the file. It does not prove the conclusion drawn from them. The owner still reads the report.
- The check needs a record to judge whether work is stuck. A report made before all steps are answered is marked unfinished.
- The six patterns are the ones met so far. A dead end of a seventh kind passes unnoticed at depth `patterns`.
- So far tried only on Windows with Claude models. Reports from other platforms and other models are welcome.

## License

MIT. See [LICENSE](LICENSE).
