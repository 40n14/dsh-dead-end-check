# Counting again, ways forward, recommending

For `--depth advise` and `--depth deep`. Read this before the step that counts the figure again. The parts marked **deep** apply only at that depth.

The rules in `SKILL.md` still hold. They guard against what capable models do most often here: defending a loop they designed, and replacing one confident estimate with another.

## Before you start: what a round costs

**deep:** when you write the "one round" sentence, also find what a round costs: time, quota, review passes, how long the owner waits. Take it from the record and put it in the `--text` of that step. If the cost has been rising from round to round, say so with the numbers. And for each pattern you answer NO, add a `--note` with what in the record rules it out; a NO without a reason is usually a pattern nobody looked for.

## Count the figure again

The figure for what is left is usually the easiest number to get, and so the widest: every item on a list, every hit of a search, every function that is not written. The work that really remains is the part of that list the goal needs.

- Pick a measure closer to the goal: what users will reach, what the monthly process uses, what the tests that matter touch.
- Use data that already exists: usage logs, a list of what is called, the task list, the record itself.
- Give a low and a high number. One neat number hides how rough the count is.
- Say what the count leaves out or adds.
- If you tested the count on a case where you know the answer, add `--checked`. Do this whenever you can.
- If the data for a closer count does not exist, answer `--none --text "<what is missing>"`. This comes first: "give a range" applies when you can count something, and a range that only restates the old figure ("0 to 43") is not a count. Saying what data is missing is useful by itself, because getting that data is often the first way forward.

**deep: build the count, then test it.** Do not stop at data that happens to exist.

- Decide what "left" should mean for this goal and write that definition in one sentence.
- Write the smallest script or query that counts it: walk the call graph from the entry points, join the task list with the usage log, sample fifty items and classify them. A rough count that exists beats an exact one that would take a week.
- Test it against a case you know. Take something that just went wrong or just got done and check that the count sees it. If the gap you hit yesterday is not in your list of gaps, the count is wrong, not the gap. `--checked` is required at this depth for this reason.
- During the check, put the script and its output in the run folder that `start` printed and use `--saved` to point to the file there. Once the owner decides, follow "After the owner decides" in `SKILL.md` to keep them with the project.

If the new count is close to the old figure, that is a result too: the estimate was right, and the problem, if there is one, is elsewhere.

## Ways forward

Enter at least three with the `alt` command, spread from small to large:

- **small**: adjust the current routine. Batch instead of one by one, one review instead of three, fix the rule instead of the example.
- **medium**: change a tool or a method. Have a person try it, write a script that lists all the cases first, use an existing library.
- **large**: change the route. Drop a requirement the goal does not need, reach the goal by a different road.

For each, write what it saves and what it costs, in plain numbers where you have them. For each pattern you answered YES, `patterns.md` gives a usual way out; start from there.

If a way forward goes against the owner's goal or a stated limit, enter it with `--conflict`. It stays in the report as a fallback, and the script will not let you recommend it. Leaving it out would hide an option from the owner; recommending it would overrule them.

**deep:** for the large option, question the route itself. Is there an existing tool, a compatibility layer, a library, a different order of work that reaches the owner's goal without most of the remaining list? Spend real effort here; this is the option the people inside the loop never look at. Check each option against the project's written agreements before you recommend it, and mark what needs the owner's approval: anything that changes the goal, the cost to the owner, or what the owner will see.

## Recommend, and ask one question

Pick one way forward and write **one** question for the owner, with your recommended answer and one fallback in it: "Switch to fixing the table rule once instead of per template? I recommend yes; the fallback is to carry on and accept about ten more rounds." One question is deliberate. A list of five decisions gets no decision.

If the check found nothing wrong, say so with `--none --text "<why carrying on is right>"`. That is a valid result.

## A second reading

**deep only.** You have been inside this work. A reader who is handed your conclusion tends to return it confirmed.

If you can start a subagent or ask another model:

- Give it the facts only: the goal in the owner's words, the round count, the cost per round, the figure, the record files. Leave out your patterns, your count and your recommendation.
- Ask it two things: where does it think this work is stuck, and what would it do instead.
- It is read-only. Say so in the brief.
- Compare. Where it agrees with you without having seen your view, that is real support. Where it differs, go back to the record, not to your own argument.

Record what came back. If you cannot get a second reading, answer `--none`; the report will say that none was done.

## Report

Run the `report` command, give the user the message it prints, and stop. Work that is already running can go on unless the user said to pause it; say in one line that it is not affected. Do not start the new approach until the owner answers. Then follow "After the owner decides" in `SKILL.md`.
