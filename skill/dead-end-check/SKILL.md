---
name: dead-end-check
description: Step back and check the approach. Is the work stuck, is the estimate of what is left wrong, is there a simpler way? Collects the goal in the owner's words, rounds so far and the remaining figure from the record, checks six dead-end patterns, counts again, lists ways forward and gives the owner one decision. Works for agents that run Python (Claude Code, Codex, Gemini CLI, Cursor, OpenCode, local models). A short practice round tests the model's judgment, and the owner chooses the depth. Use when the user asks "are we stuck", "is this a dead end", "is there a simpler way", "rethink the approach", "step back", "换个思路", "是不是走进死胡同了", "有没有更简单的办法", "复盘一下做法". Also use when the same kind of problem returns for three or more rounds or each round costs more than the last. The scope is the approach itself. Code review and bug finding are outside it. Direction changes require the owner's approval.
---

# Dead-end check

Work gets stuck quietly. Each round looks reasonable: one more fix, one more review, one more test. Nobody inside the loop sees that the tenth round is the first round again, or that the "322 left" on the status line counts things nobody will ever use. This skill makes you stop, look at the loop from outside, and put what you see in front of the owner.

The point that matters most: **measure first, conclude second.** A review from memory only repeats the judgement that built the loop. In the case this skill grew out of, the status said 322 pieces were left; a count of what users could really reach found about 26.

The work is split three ways:

- **The script** leads the steps, counts lines in the record, and checks that every quote you give really stands in the file.
- **You** supply the facts and the judgement, if a short practice round shows your judgement can be relied on.
- **The owner** decides how deep to look and whether the direction changes. The check itself changes nothing.

## The one command

Every step runs the same script, `scripts/deadend.py` in this skill's folder. You type the first command yourself:

```
python "<folder of this skill>/scripts/deadend.py" probe
```

On Windows use `py`: a bare `python` there is often a store placeholder that prints nothing and exits. On Linux and macOS use `python3` if `python` is missing. From then on the script prints the exact next command, ready to copy. You never need to build one yourself: where these files name a command such as `count` or `back`, it is the same line with that word after the script's path.

The script keeps its state (the practice-round result, the answers, the report) in `~/.dead-end-check`. If whoever set you up moved it with the environment variable `DEAD_END_CHECK_HOME`, that variable has to be set for every command; the commands the script prints do not carry it.

## Rules

1. **Do not change direction during the check.** Do not start the new approach, drop the old one, or cancel work that is running. Until the owner chooses, the check is a report and nothing else.
2. **Numbers come from the record or from a count, not from memory.** Rounds, dates, the figure for what is left: each one needs a source. If you cannot find one, say so. "Not written down" is a finding.
3. **Every claim about what happened needs a word-for-word quote** from a file. The script checks that the quote is there and refuses the answer if it is not.
4. **"No dead end" and UNSURE are good answers.** Slow work that moves by the same amount each round is not stuck. A check that finds a dead end every time is as useless as one that never does.
5. **The owner's goal and limits come first.** A way forward that goes against them is listed as a fallback only, never recommended.
6. **Stay out of private places.** The script checks the given path and its resolved path for names containing `secrets`, `private`, `diary` or `.env`, including for `--quote-file`. Leave those files alone.

## Steps

1. Do the practice round: run the `probe` command above and answer what the script asks until `grade` prints the result. Answer both parts: after part 1 the script offers to stop early, but stopping there caps the check at `patterns`. It takes about two minutes and reads only a made-up case. There are three possible results:
   - **passed**: your judgement is used, as deep as the owner asks.
   - **passed for facts and patterns only**: you collect the facts and answer the six pattern questions. You do not work out ways forward and you do not recommend.
   - **not passed**: you collect the four facts with quotes. The rest is left to the owner. That is still a useful report.

   Do not skip this because you believe you are capable. The round is cheap, and it is how the owner knows the report can be trusted.

   If you know your exact model name, start the round with `probe --model "<name>"`. Right after the round, use the `start` command exactly as `grade` prints it: its `--probe <id>` carries the result and the name. On a later day, `start --model "<name>"` in place of `--probe <id>` skips the round, for 90 days.
2. Decide how deep to look. This is the owner's choice, because it is a question of cost:

   | `--depth` | What is done | Cost |
   |---|---|---|
   | `facts` | four facts, each with a quote from the record | a few minutes |
   | `patterns` | plus: six yes/no questions about known dead-end patterns | small |
   | `advise` (default) | plus: count the "what is left" figure again from data that exists, three ways forward, one recommendation, one question for the owner | moderate |
   | `deep` | plus: build a count and test it on a known case, get a second reading from someone who has not seen your conclusion | can be large: writing a script, a subagent |

   If the user did not say, leave `--depth` out. That gives `advise`, and the message at the end tells the user that `deep` exists; you do not need to add that yourself. If you ask for more than the practice round allows, the script goes as deep as it allows and the report says so.
3. Start the check with the `start` command that `grade` printed:
   - `--topic "<what work to check>"`: a few words, for example "the importer rewrite" or "how we are chasing the login bug"
   - `--record "<file>"`: the progress record, log or task list of that work. Give it once per file. Leave it out if nothing is written down.
   - `--depth facts|patterns|advise|deep`
   - `--lang zh` or `--lang en` for the language of the report, if the default is wrong
4. Do what the script prints, one step at a time. The script numbers its own steps (`STEP 1 of N`, one per question, more of them at greater depth); all of them belong to this step. The `next` command shows the current step again; `back` takes back the last answer. Write your own words (`--text`, `--note`) in the language the user speaks; quotes stay exactly as they stand in the file.
5. When the script says the steps are finished, run the `report` command it prints. It writes `report.md` and prints a short message. Give the user that message and stop.
6. After the owner has chosen, follow "After the owner decides" below.

## The four facts

- **The goal**: what the owner said this work is for. Copy the owner's words from the record, or use `--said` if it was only said in this conversation. Do not write the goal you assumed. If you cannot find it, answer `--none`; that is a useful answer.
- **One round**: one sentence on what a single round of the work really consists of, overhead included ("... then two review passes, then re-test everything").
- **Rounds so far**: a number, counted in the record. The `count` command printed in that step counts matching lines and shows the first and last date. For `--match`, pick a word that every round's entry contains and little else does, in the record's own language. Look at the lines it prints: a match is not always a round.
- **The figure for what is left**: the number people use for "how much remains", and the line where it stands.

## The six patterns

For each one the script describes the pattern and you answer:

| Answer | When |
|---|---|
| YES | You can point to a line in the record that shows the pattern |
| NO | The record does not show it |
| UNSURE | You cannot tell from the record |

An example for the first pattern (the same kind of problem keeps coming back, and each fix handles only one example):

| What the record says | Answer | Why |
|---|---|---|
| `round 5: the date bug is back, now in the report form; that is the third form with it, fixed this one too` | YES | one line says the same kind of bug came back and was fixed for one form only |
| `round 3: date bug fixed` ... `round 4: login timeout fixed` ... `round 5: wrong colour fixed` | NO | three different problems; that is normal work |
| `round 3: fixed` ... `round 4: fixed` ... `round 5: fixed` | UNSURE | the record does not say what was fixed |

`reference/patterns.md` has the signs to look for in a record, for all six. `reference/not-a-dead-end.md` lists what has been called a dead end by mistake. Read both once before the first pattern step; they are short.

Two things go wrong here. One is saying YES because the work feels slow: slow is not stuck. The other is saying NO because you built the loop: answer from the record, as if someone else had done the work.

For YES, quote the line that shows the pattern and put any other relevant lines in `--note`. The report prints both.

If the script says `NOT SAVED` because your quote is not in the file, open the file again and copy the words. If you still cannot find them, answer NO or UNSURE.

## Counting again, ways forward, recommending (`--depth advise` and `deep`)

Read `reference/advising.md` before the step that counts the figure again. It covers how to count, how to spread the ways forward from small to large, the one question for the owner, and for `deep` the tested measurement and the second reading.

During the check, put any counting script and its output in the run folder printed by `start`. Use `--saved` to point to the file there.

## After the owner decides

- Write one entry in the work's own progress record: how the figure was counted, the data, the conclusion, what was recommended, what the owner chose. Copy `report.md` next to that record if the owner wants to keep it.
- Copy any counting script, list or result from the run folder into the project so the next check can reuse it.
- Treat the chosen approach as the default from then on. If your platform has a memory for the project, note it there.
- If the owner chose to carry on as before, do that, and do not raise the same check again until something new shows up.

## Running it without being asked

You may start a check on your own when the record shows one of these, and say in one line why:

- the same kind of problem has come back three rounds or more
- each round costs clearly more than the one before
- the figure for what is left has not gone down over several rounds

Do not run it because the work is merely long, and do not run it again on the same work until something new has shown up.

## Models that cannot run commands

A small local model, or any model reached only through an API, does not have to drive the script. The script can ask the model instead. Someone (the user, or another agent) runs one command:

```
python "<folder of this skill>/scripts/deadend.py" run --api http://127.0.0.1:5001/v1 --model "<model name>" --topic "<what work to check>" --record "<progress record>"
```

`--api` is the base address of any OpenAI-style chat API (KoboldCpp, llama.cpp server, Ollama, LM Studio, a hosted API). The script does the practice round, shows the model the record with numbered lines, asks the four facts and the six patterns one short question at a time, and writes the report. The model answers with line numbers, and the report quotes those lines. A model run this way goes no deeper than `patterns`.

The address must be on the same machine unless `--allow-remote` is given, because the record is sent to it. Requests go directly to the configured address and stop at a redirect. Leave the decision to use `--allow-remote` to the user. If the API needs a key, pass the *name* of the environment variable that holds it with `--api-key-env`.

To measure a model on the practice round alone: `probe --model "<name>"`, then `auto --api <address> --model "<name>"`.

A shorter edition of this skill for small models, `dead-end-check-basic`, has the same script and only this part of the instructions.

## If you cannot run commands at all

With no script and no API, fill in `reference/worksheet.md` by hand and give it to the user: the facts and the six patterns, with the place in the record for each answer. Do not add a recommendation. Nothing checked your quotes and you did no practice round, and the worksheet says so.

## Files in this skill

- `reference/advising.md`: counting again, ways forward, recommending (`--depth advise` and `deep`)
- `reference/patterns.md`: the six dead-end patterns with signs and examples
- `reference/not-a-dead-end.md`: things that look like a dead end and are not
- `reference/worksheet.md`: the same check on paper, for agents that cannot run commands
- `reference/calibration.md`: what the practice round contains, where the pass line sits, measured scores
- `scripts/deadend.py`: the script
- `probe/case/`: the three sample files of the practice round
