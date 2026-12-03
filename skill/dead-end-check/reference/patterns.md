# The six dead-end patterns

Each of these was met in real work before it was written down here. The script asks about them one at a time by their code. For each: what it is, the sign to look for in a record, an example, and the usual way out.

The one-line descriptions and the "usual way out" lines also stand in `scripts/deadend.py` (the `PATTERNS` list), because the script prints them. To add or change a pattern, change both places.

## PATCHING

The same kind of problem keeps coming back, and each fix handles only one example of it.

- **Sign in the record:** review or testing finds "one more case" round after round; the fixes are special cases added to the same rule; an earlier fix breaks when a later one goes in.
- **Example:** a rule for when a screen may be replaced by another went through seven review rounds. Each round found a new situation the rule got wrong, and each fix covered that one situation. It closed only when the rule itself was rewritten.
- **Usual way out:** stop fixing examples. Put the examples side by side, find the rule they share, and change that rule once.

## SERIAL

Problems are met one at a time, although they could be listed first and handled as a batch.

- **Sign in the record:** every round begins with "ran until it hit the next missing piece"; nobody knows what the next problem will be until the previous one is fixed; the same build, deploy and review overhead is paid for each single item.
- **Example:** a test script walked a program until it crashed on a missing function, the function was written, built, reviewed, and the script was started again. A scan of the program's call list would have named all the missing functions in one pass.
- **Usual way out:** make the list first (scan, search, inventory), then work through it in batches.

## OVERCHECK

Checking or polishing goes deeper than the risk needs, or covers things the goal never touches.

- **Sign in the record:** several review passes on a small change; exact comparison where "works for the user" is the goal; tests and fixes for code paths, files or cases that the goal's own description rules out.
- **Example:** time went into making a scene's 3D parts exact, although the owner's plan had already excluded that scene type.
- **Usual way out:** match the depth of checking to the risk. Drop checks on things the goal does not reach.

## WRONGTOOL

A slow tool or script is doing what a person could see in minutes, or a person keeps repeating what a script could do.

- **Sign in the record:** an automated run that takes twenty minutes to reach a spot a person reaches in five; long waits between rounds for a run to finish; or the other way round, the same manual steps typed out in round after round.
- **Example:** an automated walk-through took twenty minutes per run to find one problem. A person using the program found problems faster and found the ones that mattered to a user.
- **Usual way out:** swap them. Let a person try it for five minutes, or write the small script.

## DRIFT

The work now aims at a different or stricter target than the one the owner set.

- **Sign in the record:** the owner's words say "usable", "works for X", "by date Y"; the recent rounds are about "identical", "complete", "all of them", or about something the owner never mentioned.
- **Example:** the owner asked for something people can use. The rounds had turned into making the output match the original byte for byte.
- **Usual way out:** put the owner's own words next to what is being done and ask which target applies. Do not settle it yourself in either direction.

## NUMBER

The figure used for "how much is left" counts something much wider than the work that really remains.

- **Sign in the record:** the figure is a total from a list or a search (all items, all functions, all files); it comes with no word on which of them the goal needs; plans and forecasts are built on it.
- **Example:** the status said 322 functions were still missing. A count of the ones reachable in normal use found about 26.
- **Usual way out:** count again with a measure closer to the goal: only what will be used, reached or seen. Test the count against a known case, and give a range.
