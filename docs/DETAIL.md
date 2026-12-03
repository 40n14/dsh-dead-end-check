# Dead-end check

Work gets stuck without anyone noticing. Each round looks reasonable — one more fix, one more review, one more test — yet the tenth round is the first one over again, or the "322 left" on the status line counts things nobody will ever use. This plugin adds the **dead-end-check** skill, which has the model step back, check its own approach against the record, and put one decision in front of you.

## How to use

Start a session and ask "are we stuck here?", "is there a simpler way?" (or 是不是走进死胡同了 / 换个思路). Point the model at the progress record or log of the work. The model:

1. does a two-minute practice round on a made-up case, which decides how far its judgement is used;
2. collects four facts from the record, each with a verified quote: the goal in the owner's words, what one round consists of, the rounds so far, and the figure for what is left;
3. at the depth you choose, answers six yes/no questions about known dead-end patterns, counts the remaining work again, lists ways forward and recommends one;
4. writes a report and stops.

| Depth | What is done |
|---|---|
| `facts` | the four facts |
| `patterns` | plus the six dead-end patterns |
| `advise` (default) | plus a second count of what is left, three ways forward, one recommendation and one question for you |
| `deep` | plus a tested measurement and a second reading by someone who has not seen the conclusion |

## Safety

- The check changes nothing and does not change the direction of the work. The script writes only its own records under `~/.dead-end-check`.
- Every claim about what happened must be a word-for-word quote from the record; the script refuses quotes that are not there.
- A model that does not pass the practice round recommends nothing.
- Files named like `secrets`, `private`, `diary` or `.env` are never opened.
- The record is read by whichever model is in use, as in any session.

## Requirements

Python 3.8 or newer on the PATH (`py` on Windows, `python3` elsewhere). No additional packages are required.

Source and the GitHub edition, including a basic edition for small local models: https://github.com/40n14/dead-end-check (MIT licence).
