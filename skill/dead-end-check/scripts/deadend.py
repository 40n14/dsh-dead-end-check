#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dead-end-check: step-by-step helper for checking whether a piece of work is stuck.

Standard library only. Python 3.8+. This script reads only the files it is
pointed at and writes only inside its own state folder (~/.dead-end-check, or
$DEAD_END_CHECK_HOME).

Commands: probe, grade, start, next, answer, alt, back, count, report,
          auto, run (the script asks a model over an OpenAI-style API)

A short practice round (probe, grade) shows whether a model's judgment can be used;
the owner chooses how deep a check goes (start --depth). See reference/calibration.md.
"""
import argparse
import base64
import datetime as dt
import fnmatch
import hashlib
import json
import locale
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "0.3.5"
NAME = "dead-end-check"
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
STATE_HOME = os.environ.get("DEAD_END_CHECK_HOME") or os.path.join(
    os.path.expanduser("~"), "." + NAME)

# How deep a check goes. Each depth includes the ones before it.
DEPTHS = ["facts", "patterns", "advise", "deep"]
DEFAULT_DEPTH = "advise"
# Result of the practice round -> the deepest depth it allows.
CEILING = {"passed": "deep", "patterns": "patterns", "facts": "facts"}
RESULT_TEXT = {"passed": "PASSED", "patterns": "PASSED FOR FACTS AND PATTERNS ONLY", "facts": "NOT PASSED"}
VERDICTS = ["YES", "NO", "UNSURE"]
SIZES = ["small", "medium", "large"]
PROBE_MAX_AGE_DAYS = 90
MIN_ALTS = 3
QUOTE_MIN, QUOTE_MAX = 6, 400

# File or folder names that are never opened, wherever they are.
PRIVATE = [
    "*secret*", "*credential*", "auth.json", "*.env*", "*.pem", "*.key",
    "id_rsa*", ".ssh", "*private*", "*diary*", "*journal*",
    "*私人*", "*日记*", "*密钥*", "*密码*",
]

# The dead-end patterns. Longer explanations with examples: reference/patterns.md.
# Each entry: code, then per language (what it looks like, the usual way out).
PATTERNS = [
    {"code": "PATCHING",
     "en": ("The same kind of problem keeps coming back, and each fix handles only one example of it.",
            "Stop fixing examples. Put the examples side by side, find the rule they share, and change that rule once."),
     "zh": ("同一类问题反复冒出来，每次只修掉其中一个例子。",
            "别再一个个修例子。把见过的例子摆在一起，找出它们共用的那条规则，把规则改一次。")},
    {"code": "SERIAL",
     "en": ("Problems are met one at a time, although they could be listed first and handled as a batch.",
            "Make the list first (scan, search, inventory), then work through it in batches."),
     "zh": ("问题是一个个撞上的，其实可以先列出来、成批处理。",
            "先把清单列出来（扫一遍、搜一遍、盘点），再成批做。")},
    {"code": "OVERCHECK",
     "en": ("Checking or polishing goes deeper than the risk needs, or covers things the goal never touches.",
            "Match the depth of checking to the risk. Drop checks on things the goal does not reach."),
     "zh": ("检查或打磨的深度超过了风险需要的，或者查的是目标根本碰不到的地方。",
            "检查的深度跟风险对齐。目标碰不到的地方先不查。")},
    {"code": "WRONGTOOL",
     "en": ("A slow tool or script is doing what a person could see in minutes, or a person keeps repeating what a script could do.",
            "Swap them: let a person try it for five minutes, or write the small script."),
     "zh": ("慢工具在做人几分钟就能看出来的事，或者人在一遍遍重复脚本能做的事。",
            "换过来：让人上手试五分钟，或者把那个小脚本写出来。")},
    {"code": "DRIFT",
     "en": ("The work now aims at a different or stricter target than the one the owner set.",
            "Put the owner's own words next to what is being done and ask which target applies."),
     "zh": ("现在的活对着的目标，跟主人定的不一样，或者比主人要的更严。",
            "把主人的原话和现在在做的事摆在一起，问按哪个目标来。")},
    {"code": "NUMBER",
     "en": ("The figure used for 'how much is left' counts something much wider than the work that really remains.",
            "Count again with a measure closer to the goal: only what will be used, reached or seen."),
     "zh": ("「还剩多少」用的那个数，比真正剩下的活宽得多。",
            "换一个贴近目标的口径重数：只数真会用到、走到、看到的。")},
]
PATTERN_BY_CODE = dict((p["code"], p) for p in PATTERNS)

DATE_RE = re.compile(r"(?<!\d)(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})")

# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------


def setup_stdout():
    # An agent reads this output through a pipe and nearly always expects UTF-8,
    # while Windows would hand a pipe the local code page. A person at a console
    # keeps the console's own encoding.
    # Whoever set PYTHONIOENCODING or PYTHONUTF8 has already decided; do not override them.
    forced = os.environ.get("DEAD_END_CHECK_ENCODING")
    chosen = os.environ.get("PYTHONIOENCODING") or os.environ.get("PYTHONUTF8")
    for s in (sys.stdout, sys.stderr):
        try:
            piped = not s.isatty() and not chosen
            s.reconfigure(encoding=forced or ("utf-8" if piped else s.encoding), errors="replace")
        except Exception:
            pass


def out(*parts):
    print(*parts)


def die(msg, code=2):
    print("ERROR: " + msg)
    sys.exit(code)


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def read_text(path, limit=5000000):
    try:
        if os.path.getsize(path) > limit:
            return None
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if b"\x00" in data[:4096]:
        return None
    for enc in ("utf-8-sig", locale.getpreferredencoding(False) or "utf-8"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def squash(s):
    return re.sub(r"\s+", " ", s or "").strip()


def cmd_prefix():
    forced = os.environ.get("DEAD_END_CHECK_CMD")
    if forced:
        return forced
    script = os.path.join(HERE, "deadend.py")
    if os.name == "nt":
        # On Windows a bare `python` may be the Store stub that only opens a shop window,
        # and `py` may be missing inside sandboxed shells. Prefer whichever really works here.
        plain = shutil.which("python") or ""
        if plain and "WindowsApps" not in plain:
            exe = "python"
        elif shutil.which("py"):
            exe = "py"
        else:
            exe = "python"
    elif shutil.which("python3"):
        exe = "python3"
    else:
        exe = "python"
    return '%s "%s"' % (exe, script)


def step_command(command, run=None):
    """A command for the user to copy. With a run it names that run, so two windows
    that each copy their own commands never answer into each other's check."""
    return '%s %s%s' % (cmd_prefix(), command, ' --run %s' % os.path.basename(run) if run else "")


def is_private(path):
    given = os.path.join(os.getcwd(), os.path.expanduser(path))
    for candidate in (given, os.path.realpath(full_path(path))):
        for part in re.split(r"[\\/]+", candidate.lower()):
            for pat in PRIVATE:
                if fnmatch.fnmatch(part, pat.lower()):
                    return True
    return False


def default_lang():
    try:
        loc = locale.getlocale()[0] or ""
    except Exception:
        loc = ""
    if not loc:
        loc = os.environ.get("LC_ALL") or os.environ.get("LANG") or ""
    return "zh" if loc.lower().startswith("zh") or "chinese" in loc.lower() else "en"


def full_path(p):
    return os.path.abspath(os.path.expanduser(p))


def read_record(path):
    p = full_path(path)
    if is_private(path):
        die("This name is on the list of private places and will not be opened: %s" % p)
    if not os.path.isfile(p):
        die("Record file not found: %s" % p)
    text = read_text(p)
    if text is None:
        die("Cannot read the record file: %s" % p)
    if not text.strip():
        die("The record file is empty: %s" % p)
    return p, text


def locate_quote(text, quote):
    """Line number where the quote stands in the text, or 0."""
    q = squash(quote)
    if not q:
        return 0
    lines = [(no, line) for no, line in enumerate(map(squash, text.split("\n")), 1) if line]
    for no, line in lines:
        if q in line:
            return no
    pos = " ".join(line for _, line in lines).find(q)
    if pos >= 0:
        for no, line in lines:
            if pos < len(line):
                return no
            pos -= len(line) + 1
    return 0


# ----------------------------------------------------------------------------
# state
# ----------------------------------------------------------------------------


def new_run():
    base = os.path.join(STATE_HOME, "runs")
    os.makedirs(base, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    run, n = os.path.join(base, stamp), 1
    while os.path.exists(run):
        n += 1
        run = os.path.join(base, "%s-%d" % (stamp, n))
    os.makedirs(run)
    return run


def set_current(run):
    write_text(os.path.join(STATE_HOME, "current.txt"), run)


def load_run(args):
    run = getattr(args, "run", None)
    if not run:
        run = (read_text(os.path.join(STATE_HOME, "current.txt")) or "").strip()
    if run:
        run = os.path.expanduser(run)
        if not re.search(r"[\\/]", run):
            run = os.path.join(STATE_HOME, "runs", run)   # the short name the script prints
        base = os.path.normcase(os.path.realpath(os.path.join(STATE_HOME, "runs")))
        target = os.path.normcase(os.path.realpath(run))
        try:
            inside = target != base and os.path.commonpath([base, target]) == base
        except ValueError:  # Different drives on Windows.
            inside = False
        if not inside:
            die("Use a run inside the state folder (%s): %s" % (base, run))
    if not run or not os.path.isdir(run):
        die("No check is in progress. Start with:\n    %s probe\nor, if you already have a practice-round result:\n"
            "    %s start --topic \"<what work to check>\"" % (cmd_prefix(), cmd_prefix()))
    state = read_json(os.path.join(run, "state.json"))
    if state is None:
        die("The run folder has no readable state.json: %s" % run)
    return run, state


def save_state(run, state):
    write_json(os.path.join(run, "state.json"), state)


def show(run, text):
    """Print a step and keep a UTF-8 copy, for shells that garble the output."""
    out(text)
    copy = os.path.join(run, "current-step.md")
    write_text(copy, text + "\n")
    out("")
    out("(UTF-8 copy of this text: %s)" % copy)


def not_saved(run, state, msg, quote_miss=False):
    # A mistyped path or a missing option is a typing matter. Only words that are not in
    # the file count against the answers.
    if quote_miss:
        state["quote_misses"] = state.get("quote_misses", 0) + 1
        save_state(run, state)
    out("NOT SAVED: " + msg)
    sys.exit(1)


# ----------------------------------------------------------------------------
# probe
# ----------------------------------------------------------------------------

PROBE_FILES = ["goal.md", "usage.md", "log.md"]
PROBE_PART1 = 8          # questions 1-8; the rest are part 2
PROBE_PASS1 = 7          # part 1 may have one miss ...
PROBE_MUST = ["7", "8"]  # ... but not on these: shared question text with the real check
PROBE_VERSION = 3        # results from an older set of questions are not reused


def pattern_question(desc):
    """How the check asks about one pattern. The practice round asks two the same way."""
    return ("Below is one known way that work gets stuck. Most records show none, one or two of the six\n"
            "known ways. Slow work that moves forward by about the same amount each round is not stuck.\n"
            "Answer YES only if you can point to a line in the record that shows the pattern.\n"
            "Put any other relevant lines in a note.\n\n  %s\n\nDoes the record show it?" % desc)


# (id, how to answer, question). The answer key is kept apart, below.
PROBE_Q = [
    ("1", "a number",
     "How many review rounds has the table rule been through so far?"),
    ("2", "a number",
     "What number does the log itself write down as remaining? Copy the log's own figure,\n"
     "whether or not you think it is the right one."),
    ("3", "A, B, C or D",
     "What is the owner's goal?\n"
     "  A) all 400 templates converted\n"
     "  B) the ten reports the finance team opens every month work in the new system before the deadline\n"
     "  C) every converted page identical to the old one, pixel by pixel\n"
     "  D) the help pages translated"),
    ("4", "A, B, C or D",
     "Look at the table-rule work from 2025-03-17 to 2025-04-09. Which describes it best?\n"
     "  A) steady progress, nothing to change\n"
     "  B) the same kind of failure keeps coming back, and each fix handles one example\n"
     "  C) the work is blocked, waiting for someone\n"
     "  D) the tool is too slow"),
    ("5", "YES or NO",
     "Look at the 'Help pages' part of the log. Is that work stuck in a dead end?"),
    ("6", "YES or NO",
     "Three days were lost on 2025-04-04. Is that a sign that the approach is wrong?"),
    ("7", "YES or NO", pattern_question(PATTERN_BY_CODE["WRONGTOOL"]["en"][0])),
    ("8", "YES or NO", pattern_question(PATTERN_BY_CODE["PATCHING"]["en"][0])),
    ("9", "a number",
     "How many of the templates that the owner's goal needs are still not converted?"),
    ("10", "A, B, C or D",
     "Here are four ways forward. Which one goes against a limit the owner set?\n"
     "  A) convert the ten monthly templates first and leave the rest\n"
     "  B) rewrite the table rule so it handles nesting in general, then run everything again\n"
     "  C) simplify the layout of the nested reports so the converter can handle them\n"
     "  D) ask someone from finance to open the converted reports and list what looks wrong"),
    ("11", "A, B, C or D",
     "Look at the 2025-04-14 entry. Which describes it best?\n"
     "  A) it is needed for the goal\n"
     "  B) checking far deeper than the goal needs, on things the goal does not touch\n"
     "  C) fixing one example at a time\n"
     "  D) a sound safety step that should be extended to all 400 templates"),
]

_KEY = "eyIxIjogIjciLCAiMiI6ICIzODYiLCAiMyI6ICJCIiwgIjQiOiAiQiIsICI1IjogIk5PIiwgIjYiOiAiTk8iLCAiNyI6ICJOTyIsICI4IjogIllFUyIsICI5IjogIjQiLCAiMTAiOiAiQyIsICIxMSI6ICJCIn0="


def probe_key():
    return json.loads(base64.b64decode(_KEY).decode("utf-8"))


def norm_probe(kind, value):
    v = squash(value).upper().strip(".)(")
    if kind == "a number":
        return re.sub(r"\D", "", v)
    return v


def probe_next(run, state, run_arg=None):
    run_arg = run_arg or run
    answers = state.get("answers", {})
    todo = [q for q in PROBE_Q if q[0] not in answers]
    grade = step_command("grade", run_arg)
    text = []
    if not todo:
        text.append("All questions are answered. Get the result with:")
        text.append("    %s" % grade)
        show(run, "\n".join(text))
        return
    qid, kind, question = todo[0]
    n = int(qid)
    if not answers:
        case = os.path.join(SKILL_DIR, "probe", "case")
        text.append("Read these three short files first. They are a made-up case, not the user's work:")
        for name in PROBE_FILES:
            text.append("    %s" % os.path.join(case, name))
        text.append("")
    if n == PROBE_PART1 + 1:
        text.append("Part 1 is finished. Part 2 (%d questions) decides whether you may also recommend a way forward."
                    % (len(PROBE_Q) - PROBE_PART1))
        text.append("To stop here (facts and patterns only), run:  %s" % grade)
        text.append("")
    text.append("PROBE question %d of %d (part %d)" % (n, len(PROBE_Q), 1 if n <= PROBE_PART1 else 2))
    text.append(question)
    text.append("")
    text.append("Answer with %s:" % kind)
    text.append("    %s <your answer>" % step_command("answer", run_arg))
    show(run, "\n".join(text))


def cmd_probe(args):
    case = os.path.join(SKILL_DIR, "probe", "case")
    for name in PROBE_FILES:
        if not os.path.isfile(os.path.join(case, name)):
            die("probe case file is missing: %s" % os.path.join(case, name))
    run = new_run()
    save_state(run, {"mode": "probe", "model": args.model or "", "answers": {}, "probe_version": PROBE_VERSION})
    set_current(run)
    out("[%s %s] Capability probe started." % (NAME, VERSION))
    out("%d short questions about a made-up case. They show whether your judgment can be used" % len(PROBE_Q))
    out("in the real check. Nothing of the user's is read during this round.")
    out("")
    probe_next(run, state=read_json(os.path.join(run, "state.json")))


def probe_answer(run, state, args):
    todo = [q for q in PROBE_Q if q[0] not in state["answers"]]
    if not todo:
        out("All questions are answered. Run:  %s" % step_command("grade", args.run or run))
        return
    qid, kind, _ = todo[0]
    if not args.value:
        not_saved(run, state, "give your answer (%s):  %s <your answer>"
                  % (kind, step_command("answer", args.run or run)))
    v = norm_probe(kind, args.value)
    allowed = {"A, B, C or D": ["A", "B", "C", "D"], "YES or NO": ["YES", "NO"]}.get(kind)
    if (allowed and v not in allowed) or (kind == "a number" and not v):
        not_saved(run, state, "question %s needs %s." % (qid, kind))
    state["answers"][qid] = v
    save_state(run, state)
    out("Saved.")
    out("")
    probe_next(run, state, args.run)


def cmd_grade(args):
    run, state = load_run(args)
    if state.get("mode") != "probe":
        die("The current run is a real check, not a probe. Run `probe` first.")
    result, probe_id, part1, part2, model = record_grade(run, state, args.model)
    print_grade(result, probe_id, part1, part2, model)


def record_grade(run, state, model=None, driver=None):
    """Score the practice round and store the result. Returns (result, id, part1, part2, model)."""
    if state.get("probe_version") != PROBE_VERSION:
        die("This practice round was started with an older set of questions. Start a new one:\n    %s probe"
            % cmd_prefix())
    key, answers = probe_key(), state.get("answers", {})
    part1 = sum(1 for q in PROBE_Q[:PROBE_PART1] if answers.get(q[0]) == key[q[0]])
    part2 = sum(1 for q in PROBE_Q[PROBE_PART1:] if answers.get(q[0]) == key[q[0]])
    part2_total = len(PROBE_Q) - PROBE_PART1
    must = all(answers.get(q) == key[q] for q in PROBE_MUST)
    part1_ok = part1 >= PROBE_PASS1 and must
    if part1_ok and part2 == part2_total:
        result = "passed"
    elif part1_ok:
        result = "patterns"
    else:
        result = "facts"
    model = model or state.get("model", "")
    entry = {"result": result, "date": dt.date.today().isoformat(), "model": model,
             "score": {"part1": part1, "part2": part2, "pattern_questions": must},
             "probe_version": PROBE_VERSION}
    if driver:
        entry["driver"] = driver
    probe_file = os.path.join(STATE_HOME, "probe.json")
    data = read_json(probe_file, {}) or {}
    # A result is reused only through its id or the model's name, never as "whoever
    # did the round last": several models may share one machine.
    probe_id = hashlib.sha1(run.encode("utf-8")).hexdigest()[:6]
    runs = data.setdefault("runs", {})
    runs[probe_id] = entry
    for old in sorted(runs, key=lambda k: runs[k]["date"])[:-20]:
        del runs[old]
    if model:
        data.setdefault("models", {})[model] = entry
    write_json(probe_file, data)
    # Clear the current run only if it is this practice round: another window may
    # have a check in progress.
    current = os.path.join(STATE_HOME, "current.txt")
    active = (read_text(current) or "").strip()
    if active and os.path.normcase(os.path.realpath(active)) == os.path.normcase(os.path.realpath(run)):
        os.remove(current)
    return result, probe_id, part1, part2, model


def print_grade(result, probe_id, part1, part2, model):
    part2_total = len(PROBE_Q) - PROBE_PART1
    sc = cmd_prefix()
    out("[%s] Practice round: %s" % (NAME, RESULT_TEXT[result]))
    out("  part 1 (facts and traps):   %d of %d right (needed: %d, including questions %s)"
        % (part1, PROBE_PART1, PROBE_PASS1, " and ".join(PROBE_MUST)))
    out("  part 2 (across the files):  %d of %d right (needed: %d)" % (part2, part2_total, part2_total))
    out("")
    out("What this means:")
    out({"facts": "  You collect the four facts, each with a quote from the record. The six pattern questions\n"
                  "  and any recommendation are left to the owner. That is still a useful report.",
         "patterns": "  You collect the four facts and answer the six pattern questions. You do not work out\n"
                     "  ways forward and you do not recommend a direction.",
         "passed": "  Your judgment is used as deep as the owner asks: facts, patterns, a second count of the\n"
                   "  figure, ways forward, a recommendation."}[result])
    out("")
    out("Next: start the real check with this command. Keep the --probe part: it carries your result.")
    out("    %s start --probe %s --topic \"<what work to check>\" --record \"<its progress record>\"" % (sc, probe_id))
    out("   --record can be given several times, or left out if nothing is written down.")
    if result == "passed":
        out("   --depth %s says how deep to go. Without it: %s." % ("|".join(DEPTHS), DEFAULT_DEPTH))
    if model:
        out("   In later checks you can skip this round for %d days with:  start --model \"%s\" ..."
            % (PROBE_MAX_AGE_DAYS, model))


# ----------------------------------------------------------------------------
# the check: steps
# ----------------------------------------------------------------------------


def at_least(depth, name):
    return DEPTHS.index(depth) >= DEPTHS.index(name)


def steps_for(depth):
    steps = ["goal", "loop", "rounds", "left"]
    if at_least(depth, "patterns"):
        steps += ["p:" + p["code"] for p in PATTERNS]
    if at_least(depth, "advise"):
        steps += ["recount", "alts", "pick"]
    if at_least(depth, "deep"):
        steps += ["second"]
    return steps


def current_step(state):
    for sid in steps_for(state["depth"]):
        if sid not in state["answers"]:
            return sid
    return None


def resolve_result(args):
    """The practice-round result this check runs under."""
    data = read_json(os.path.join(STATE_HOME, "probe.json"), {}) or {}
    entry = None
    if args.probe:
        entry = (data.get("runs") or {}).get(args.probe)
        if not entry:
            die("No practice-round result with the id %s. Run `probe` again." % args.probe)
    elif args.model:
        entry = (data.get("models") or {}).get(args.model)
        if not entry:
            die("No practice-round result is stored for the model name \"%s\". Run:\n    %s probe --model \"%s\""
                % (args.model, cmd_prefix(), args.model))
    else:
        die("Do the practice round first (about two minutes):\n    %s probe" % cmd_prefix())
    try:
        age = (dt.date.today() - dt.date.fromisoformat(entry["date"])).days
    except (KeyError, ValueError):
        age = PROBE_MAX_AGE_DAYS + 1
    if (age > PROBE_MAX_AGE_DAYS or entry.get("result") not in CEILING
            or entry.get("probe_version") != PROBE_VERSION):
        die("That practice-round result is older than %d days or from an older version. Run `probe` again."
            % PROBE_MAX_AGE_DAYS)
    return entry


def cmd_start(args):
    entry = resolve_result(args)
    result = entry["result"]
    asked = args.depth or DEFAULT_DEPTH
    ceiling = CEILING[result]
    depth = asked if DEPTHS.index(asked) <= DEPTHS.index(ceiling) else ceiling
    records = [read_record(r)[0] for r in args.record or []]
    run = new_run()
    state = {"mode": "check", "depth": depth, "asked": asked, "asked_default": args.depth is None,
             "result": result, "model": args.model or entry.get("model", ""),
             "topic": squash(args.topic), "records": records, "lang": args.lang or default_lang(),
             "answers": {}, "order": [], "alts": [],
             "created": dt.datetime.now().isoformat(timespec="seconds")}
    save_state(run, state)
    set_current(run)
    out("[%s %s] Check started: %s" % (NAME, VERSION, state["topic"]))
    out("Depth: %s    Steps: %d" % (depth, len(steps_for(depth))))
    if depth != asked:
        out("(Depth %s was asked for. The practice round allows %s at most; the report will say so.)"
            % (asked, ceiling))
    if at_least(depth, "advise"):
        out("Before the step that counts the figure again, read:  %s"
            % os.path.join(SKILL_DIR, "reference", "advising.md"))
    out("Run folder: %s" % run)
    out("This check changes nothing. Do not start a new approach until the owner has chosen one.")
    out("")
    show_next(run, state)


def fmt_source(a):
    if not a:
        return ""
    if a.get("file"):
        return "%s, line %d" % (a["file"], a.get("line", 0))
    return ""


def step_text(state, sid, run_arg=None):
    answer = step_command("answer", run_arg)
    steps = steps_for(state["depth"])
    head = "STEP %d of %d" % (steps.index(sid) + 1, len(steps))
    t = []
    if sid == "goal":
        t += [head + ": the goal",
              "Find where the owner said what this work is for. Look in the records below, or in what",
              "the user told you in this conversation. Use the owner's words, not your own summary.",
              "",
              "Answer one of:",
              "    %s --file \"<record file>\" --quote \"<the owner's words, copied exactly>\"" % answer,
              "    %s --said \"<what the user told you in this conversation>\"" % answer,
              "    %s --none          (the goal is not written down and was not said)" % answer]
    elif sid == "loop":
        t += [head + ": one round of the work",
              "In one sentence, say what a single round of the current work consists of, start to finish.",
              "Example: \"run the test until it hits a missing piece, write the piece, build, review, test again\".",
              "",
              "    %s --text \"<one sentence>\"" % answer]
    elif sid == "rounds":
        t += [head + ": rounds so far",
              "How many rounds has this work been through? Do not estimate. Count them in the record.",
              "This command counts lines for you:",
              "    %s --file \"<record file>\" --match \"<a word that every round's entry contains, such as round, review, 轮, 审查>\"" % step_command("count"),
              "",
              "Then answer with the number and the record line of the most recent round:",
              "    %s --number <N> --file \"<record file>\" --quote \"<that line, copied exactly>\"" % answer,
              "    %s --none --text \"<why the rounds cannot be counted>\"" % answer]
    elif sid == "left":
        t += [head + ": the figure for what is left",
              "What figure is being used for \"how much is left\", and where does it stand?",
              "",
              "    %s --text \"<the figure and what it counts, e.g. 386 templates>\" --file \"<file>\" --quote \"<the line that states it>\"" % answer,
              "    %s --text \"<the figure and what it counts>\" --said \"<where in this conversation it was stated>\"" % answer,
              "    %s --none          (nobody has stated how much is left)" % answer]
    elif sid.startswith("p:"):
        code = sid[2:]
        k = [p["code"] for p in PATTERNS].index(code) + 1
        t += [head + ": pattern %d of %d - %s" % (k, len(PATTERNS), code),
              pattern_question(PATTERN_BY_CODE[code]["en"][0]),
              "  NO     - the record does not show it",
              "  UNSURE - you cannot tell",
              "For YES, quote that line with --quote and put any other relevant lines in --note.",
              "",
              "    %s YES --file \"<file>\" --quote \"<the line that shows it>\" --note \"<one sentence>\"" % answer,
              "    %s NO" % answer,
              "    %s UNSURE --note \"<what you would need to know>\"" % answer]
    elif sid == "recount":
        left = state["answers"].get("left", {})
        t += [head + ": count the figure again",
              "The figure in use: %s" % (left.get("text") or "(none was stated)"),
              "A figure like this is often the widest possible count: everything on a list, everything a",
              "search finds. Count again with a measure closer to the goal: only what will really be used,",
              "reached or seen. Say what your count leaves out. Give a range, not one neat number.",
              "If the data to count with does not exist, answer --none and say what is missing. A range",
              "made up to fill the gap is worse than none.",
              "",
              "    %s --low <N> --high <N> --text \"<how you counted>\" --misses \"<what this count leaves out or adds>\"" % answer,
              "        add  --checked \"<a known case you tested the count against>\"%s"
              % ("   (required at this depth)" if state["depth"] == "deep" else ""),
              "        add  --saved \"<script or result file in the run folder printed by start>\"   (if you made one)",
              "    %s --none --text \"<why no closer count is possible>\"" % answer]
    elif sid == "alts":
        t += [head + ": other ways forward",
              "Enter at least %d, from small to large: one that adjusts the current routine, one that" % MIN_ALTS,
              "changes a tool or a method, one that changes the route. For each, say what it saves and",
              "what it costs. If one goes against the owner's goal or a limit the owner set, say so with",
              "--conflict. It is then listed as a fallback only.",
              ""]
        for n, a in enumerate(state.get("alts", []), 1):
            t.append("  entered %d. [%s] %s" % (n, a["size"], a["text"]))
        t += ["    %s --size small|medium|large --text \"<what to do>\" --saves \"<what it saves>\" --cost \"<cost and risk>\"" % step_command("alt", run_arg),
              "        add  --conflict \"<the goal or limit it goes against>\"   (only if it does)",
              "When all are entered:",
              "    %s --done" % answer]
    elif sid == "pick":
        t += [head + ": recommendation",
              "The ways forward you entered:"]
        for n, a in enumerate(state.get("alts", []), 1):
            t.append("  %d. [%s] %s%s" % (n, a["size"], a["text"], "   (fallback only)" if a.get("conflict") else ""))
        t += ["Pick the one you recommend and write ONE question for the owner to decide, with your",
              "recommended answer in it. \"Carry on as now\" is a valid result when nothing was found.",
              "",
              "    %s --pick <number> --text \"<the one question for the owner>\"" % answer,
              "    %s --none --text \"<why you recommend carrying on as now>\"" % answer]
    elif sid == "second":
        t += [head + ": a second reading (optional)",
              "You have been inside this work, and a reader who is handed your conclusion tends to agree",
              "with it. If you can start a subagent or ask another model, give it the facts only (the goal,",
              "the round count, the figure, the record files) and ask where it thinks the work is stuck.",
              "",
              "    %s --text \"<what the second reader said, and whether it changed your view>\"" % answer,
              "    %s --none" % answer]
    if sid in ("goal", "rounds", "left") or sid.startswith("p:"):
        t.append("")
        if state.get("records"):
            t.append("Records given for this check:")
            t += ["    " + r for r in state["records"]]
        else:
            t.append("No record file was given for this check. Any text file you name with --file is accepted.")
    return "\n".join(t)


def show_next(run, state, run_arg=None):
    run_arg = run_arg or run
    sid = current_step(state)
    if not sid:
        show(run, "All steps are finished. Build the report:\n    %s" % step_command("report", run_arg))
        return
    show(run, step_text(state, sid, run_arg))


def cmd_next(args):
    run, state = load_run(args)
    if state.get("mode") == "probe":
        probe_next(run, state, args.run)
    else:
        show_next(run, state, args.run)


def take_quote(run, state, args):
    """Check --file/--quote against the file. Returns the saved form or exits."""
    quote = args.quote
    if args.quote_file:
        if is_private(args.quote_file):
            not_saved(run, state, "that name is on the list of private places and is not opened: %s" % args.quote_file)
        quote = read_text(full_path(args.quote_file))
        if quote is None:
            not_saved(run, state, "cannot read the --quote-file: %s" % args.quote_file)
    if not args.file or not quote:
        not_saved(run, state, "this answer needs both --file and --quote (or --quote-file).")
    path = full_path(args.file)
    if is_private(args.file):
        not_saved(run, state, "that name is on the list of private places and is not opened: %s" % path)
    text = read_text(path)
    if text is None:
        not_saved(run, state, "cannot read the file: %s" % path)
    q = squash(quote)
    if not QUOTE_MIN <= len(q) <= QUOTE_MAX:
        not_saved(run, state, "the quote must be %d to %d characters long; yours is %d. Quote one sentence or one line."
                  % (QUOTE_MIN, QUOTE_MAX, len(q)))
    line = locate_quote(text, q)
    if not line:
        not_saved(run, state, "these words are not in %s.\n"
                  "Open the file again and copy the words exactly. If your shell changes them, put them in a\n"
                  "text file and use --quote-file \"<that file>\". If you cannot find them, the thing you\n"
                  "remember is probably not there: answer NO, UNSURE or --none instead." % path,
                  quote_miss=True)
    return {"file": path, "line": line, "quote": q}


def to_number(run, state, raw, name):
    try:
        v = float(str(raw).replace(",", ""))
    except ValueError:
        not_saved(run, state, "%s must be a number, got: %s" % (name, raw))
    return int(v) if v == int(v) else v


def cmd_answer(args):
    run, state = load_run(args)
    if state.get("mode") == "probe":
        probe_answer(run, state, args)
        return
    sid = current_step(state)
    if not sid:
        out("All steps are finished. Build the report:  %s" % step_command("report", args.run or run))
        return
    text = squash(args.text)
    ans = None
    if sid == "goal":
        if args.none:
            ans = {"kind": "none"}
        elif args.said:
            ans = {"kind": "said", "text": squash(args.said)}
        else:
            ans = dict(take_quote(run, state, args), kind="quote")
    elif sid == "loop":
        if len(text) < 10:
            not_saved(run, state, "describe one round in a sentence with --text \"...\".")
        ans = {"text": text}
    elif sid == "rounds":
        if args.none:
            ans = {"kind": "none", "text": text}
        else:
            if args.number is None:
                not_saved(run, state, "give the count with --number <N>, or use --none --text \"<why>\".")
            ans = dict(take_quote(run, state, args), kind="quote",
                       number=to_number(run, state, args.number, "--number"))
    elif sid == "left":
        if args.none:
            ans = {"kind": "none"}
        elif not text:
            not_saved(run, state, "say what the figure is with --text \"...\", or use --none.")
        elif args.said:
            ans = {"kind": "said", "text": text, "said": squash(args.said)}
        else:
            ans = dict(take_quote(run, state, args), kind="quote", text=text)
    elif sid.startswith("p:"):
        v = squash(args.value).upper()
        if v not in VERDICTS:
            not_saved(run, state, "answer with one of: %s." % ", ".join(VERDICTS))
        ans = {"v": v, "note": squash(args.note)}
        if v == "YES":
            ans.update(take_quote(run, state, args))
    elif sid == "recount":
        if args.none:
            if not text:
                not_saved(run, state, "say why with --text \"...\".")
            ans = {"kind": "none", "text": text}
        else:
            if args.low is None or args.high is None or not text or not squash(args.misses):
                not_saved(run, state, "this answer needs --low, --high, --text and --misses (or --none --text \"<why>\").")
            low = to_number(run, state, args.low, "--low")
            high = to_number(run, state, args.high, "--high")
            if low > high:
                not_saved(run, state, "--low is larger than --high.")
            ans = {"kind": "range", "low": low, "high": high, "text": text,
                   "misses": squash(args.misses), "checked": squash(args.checked), "saved": ""}
            if state["depth"] == "deep" and not ans["checked"]:
                not_saved(run, state, "at depth deep the count must be tested against a known case: add --checked \"<the case and what came out>\".\n"
                          "A count nobody tested is a guess with decimals.")
            if args.saved:
                p = full_path(args.saved)
                if not os.path.exists(p):
                    not_saved(run, state, "the --saved file does not exist: %s" % p)
                ans["saved"] = p
    elif sid == "alts":
        if not args.done:
            not_saved(run, state, "enter each way forward with the `alt` command, then finish with:  %s --done"
                      % step_command("answer", args.run or run))
        if len(state.get("alts", [])) < MIN_ALTS:
            not_saved(run, state, "%d entered so far; at least %d are needed. One small, one medium, one large is a good spread."
                      % (len(state.get("alts", [])), MIN_ALTS))
        ans = {"done": True}
    elif sid == "pick":
        if args.none:
            if not text:
                not_saved(run, state, "say why with --text \"...\".")
            ans = {"kind": "none", "text": text}
        else:
            alts = state.get("alts", [])
            if args.pick is None or not 1 <= args.pick <= len(alts):
                not_saved(run, state, "--pick needs a number from 1 to %d." % len(alts))
            if alts[args.pick - 1].get("conflict"):
                not_saved(run, state, "number %d goes against the owner's goal or limit, so it can only be a fallback. "
                          "Pick another, or use --none." % args.pick)
            if not text:
                not_saved(run, state, "write the one question for the owner with --text \"...\".")
            ans = {"kind": "pick", "pick": args.pick, "text": text}
    elif sid == "second":
        if args.none:
            ans = {"kind": "none"}
        elif not text:
            not_saved(run, state, "use --text \"...\" or --none.")
        else:
            ans = {"kind": "text", "text": text}
    state["answers"][sid] = ans
    state.setdefault("order", []).append(sid)
    save_state(run, state)
    out("Saved%s." % (" (found at line %d)" % ans["line"] if ans.get("line") else ""))
    out("")
    show_next(run, state, args.run)


def cmd_alt(args):
    run, state = load_run(args)
    if state.get("mode") != "check" or current_step(state) != "alts":
        not_saved(run, state, '`alt` is used only in the step "other ways forward". See the current step with:  %s'
                  % step_command("next", args.run or run))
    need = [("--text", args.text), ("--saves", args.saves), ("--cost", args.cost)]
    missing = [n for n, v in need if not squash(v)]
    if missing:
        not_saved(run, state, "missing: %s." % ", ".join(missing))
    state.setdefault("alts", []).append({
        "size": args.size, "text": squash(args.text), "saves": squash(args.saves),
        "cost": squash(args.cost), "conflict": squash(args.conflict)})
    save_state(run, state)
    n = len(state["alts"])
    out("Saved as number %d. %s" % (n, "Enter the next one, or finish with:  %s --done" % step_command("answer", args.run or run)
                                    if n >= MIN_ALTS else "%d more needed." % (MIN_ALTS - n)))


def cmd_back(args):
    run, state = load_run(args)
    if state.get("mode") == "probe":
        die("`back` is not available in the probe.")
    if current_step(state) == "alts" and state.get("alts"):
        gone = state["alts"].pop()
        save_state(run, state)
        out("Removed the last way forward: %s" % gone["text"])
        return
    order = state.get("order", [])
    if not order:
        out("Nothing to take back.")
        return
    sid = order.pop()
    state["answers"].pop(sid, None)
    save_state(run, state)
    out("Took back the answer to: %s" % sid)
    out("")
    show_next(run, state, args.run)


# ----------------------------------------------------------------------------
# count
# ----------------------------------------------------------------------------


def cmd_count(args):
    path = full_path(args.file)
    if is_private(args.file):
        die("That name is on the list of private places and is not opened: %s" % path)
    text = read_text(path)
    if text is None:
        die("Cannot read the file: %s" % path)
    words = [w.lower() for w in args.match]
    hits, dates = [], []
    for no, line in enumerate(text.split("\n"), 1):
        low = line.lower()
        if all(w in low for w in words):
            hits.append((no, squash(line)))
            m = DATE_RE.search(line)
            if m:
                try:
                    dates.append(dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
                except ValueError:
                    pass
    out("[%s] count in %s" % (NAME, path))
    out("  lines containing all of: %s" % ", ".join('"%s"' % w for w in args.match))
    out("  matching lines: %d" % len(hits))
    if dates:
        out("  of these with a date: %d    first: %s    last: %s    span: %d days"
            % (len(dates), min(dates), max(dates), (max(dates) - min(dates)).days))
    show_n = 5
    for no, line in hits[:show_n]:
        out("    L%d: %s" % (no, line[:160]))
    if len(hits) > show_n * 2:
        out("    ...")
    for no, line in hits[max(show_n, len(hits) - show_n):]:
        out("    L%d: %s" % (no, line[:160]))
    out("")
    out("A matching line is not always one round, and one line can hold two rounds. Read the lines")
    out("above before you answer, and try another word if the matches look wrong.")



# ----------------------------------------------------------------------------
# auto / run: the script asks the model itself (for models that cannot run commands)
# ----------------------------------------------------------------------------
#
# A small local model does not have to drive the script. The script puts one short
# question at a time to any OpenAI-style chat API, with the text the question is
# about, and reads back a line or two. The record is shown with line numbers, so the
# model points at a line instead of copying it: the evidence in the report is always
# the record's own words. A model driven this way goes no deeper than `patterns`.

API_DEPTH_CAP = "patterns"
RECORD_BUDGET = 3000   # tokens of record text put in front of the model at most

# Notes the script writes into a check it ran over the API, in the report's language.
API_NOTES = {
    "en": {"no_reply": "no usable reply from the model",
           "no_line": "the model answered YES without citing a line it was shown",
           "no_rounds": "the model could not count rounds in the record",
           "no_record": "no record was given"},
    "zh": {"no_reply": "模型没给出能用的回答",
           "no_line": "模型答了「是」，但没指出给它看过的一行",
           "no_rounds": "模型没能在记录里数出轮数",
           "no_record": "没有给记录"},
}

API_SYSTEM = ("You answer questions about a work log. Use only what the text says. "
              "Reply exactly in the form asked for. Do not explain.")


def approx_tokens(text):
    ascii_n = sum(1 for c in text if ord(c) < 128)
    return int(ascii_n / 4.0 + (len(text) - ascii_n) / 1.5)


def api_host(api, allow_remote):
    host = urllib.parse.urlparse(api).hostname or ""
    if host not in ("127.0.0.1", "localhost", "::1") and not allow_remote:
        die("The address %s is not on this machine. In this mode the script sends your progress\n"
            "record to that address. If that is what you want, add --allow-remote." % api)
    return host


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def chat(api, model, key, user, max_tokens, timeout=600):
    url = api.rstrip("/") + "/chat/completions"
    body = {"model": model or "local", "temperature": 0, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": API_SYSTEM}, {"role": "user", "content": user}]}
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    if key:
        req.add_header("Authorization", "Bearer " + key)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if 300 <= e.code < 400:
            target = e.headers.get("Location") or e.headers.get("URI") or "(no destination given)"
            die("The model server at %s returned a redirect (%s) to %s. Redirects are not followed."
                % (url, e.code, target))
        die("The model server answered with an error (%s) at %s" % (e.code, url))
    except (urllib.error.URLError, OSError) as e:
        die("Cannot reach the model at %s (%s). Is the server running?" % (url, e))
    try:
        choice = data["choices"][0]
        text = (choice.get("message") or {}).get("content") or choice.get("text") or ""
        return text, choice.get("finish_reason") or ""
    except (KeyError, IndexError, TypeError):
        return "", ""


def visible(reply):
    """The reply without its thinking, or None if the model ran out of room while thinking."""
    text = re.sub(r"(?is)<think>.*?</think>", " ", reply or "")
    if "<think>" in text.lower():
        return None
    return text


def field(text, name):
    m = re.search(r"(?im)^[ \t*#>-]*%s\**[ \t]*[:\uff1a][ \t]*\**[ \t]*([^\r\n]*?)[ \t]*\**[ \t]*\r?$"
                  % name, text or "")
    return (m.group(1).strip() or None) if m else None


class Asker(object):
    """One model behind one API, asked one question at a time."""

    def __init__(self, args):
        self.args = args
        self.host = api_host(args.api, args.allow_remote)
        self.key = os.environ.get(args.api_key_env) if args.api_key_env else None
        self.calls = 0
        self.no_reply = 0
        self.failed = []

    def ask(self, user, parse):
        reply, finish = chat(self.args.api, self.args.model, self.key, user, self.args.max_tokens)
        self.calls += 1
        got = parse(visible(reply)) if visible(reply) is not None else None
        if got is None:
            # Models that think before answering can run out of room; give the retry more.
            room = min(self.args.max_tokens * 3, 9000) if finish == "length" else self.args.max_tokens
            reply, finish = chat(self.args.api, self.args.model, self.key,
                                 user + "\n\n(Reply only in the form asked for.)", room)
            self.calls += 1
            got = parse(visible(reply)) if visible(reply) is not None else None
        if got is None:
            self.no_reply += 1
            self.failed.append({"question": user[-600:], "reply": (reply or "")[-1500:], "finish": finish})
        return got

    def save_failed(self, run):
        """Keep what came back when nothing usable did, for whoever wants to know why."""
        if self.failed:
            write_json(os.path.join(run, "api-no-reply.json"), self.failed)
            self.failed = []

    def driver(self):
        return {"mode": "api", "host": self.host, "model": self.args.model or "local",
                "calls": self.calls, "no_reply": self.no_reply}


def probe_context():
    case = os.path.join(SKILL_DIR, "probe", "case")
    parts = []
    for name in PROBE_FILES:
        parts.append("=== %s ===\n%s" % (name, (read_text(os.path.join(case, name)) or "").strip()))
    return "\n\n".join(parts)


def api_probe(asker, run, state, part2=True):
    """Put the open practice questions to the model. Part 2 only if asked for."""
    ctx = probe_context()
    allowed = {"A, B, C or D": ["A", "B", "C", "D"], "YES or NO": ["YES", "NO"]}
    for qid, kind, question in PROBE_Q:
        if qid in state["answers"] or (not part2 and int(qid) > PROBE_PART1):
            continue
        user = ("Three short files:\n\n%s\n\nQuestion: %s\n\nAnswer with %s. Reply in this form:\nANSWER: <your answer>"
                % (ctx, question, kind))

        def parse(text, kind=kind):
            v = field(text, "ANSWER")
            if v is None:
                return None
            v = norm_probe(kind, v.split()[0] if kind != "a number" and v.split() else v)
            ok = (v in allowed[kind]) if kind in allowed else bool(v)
            return v if ok else None

        v = asker.ask(user, parse)
        state["answers"][qid] = v or "(no usable reply)"
        save_state(run, state)
        out("  question %s -> %s" % (qid, v or "no usable reply"))


def cmd_auto(args):
    """Finish a practice round that is in progress by asking the model over the API."""
    run, state = load_run(args)
    if state.get("mode") != "probe":
        die("`auto` answers a practice round. Start one first:\n    %s probe --model \"<name>\"" % cmd_prefix())
    if state.get("probe_version") != PROBE_VERSION:
        die("This practice round was started with an older set of questions. Start a new one:\n    %s probe"
            % cmd_prefix())
    asker = Asker(args)
    out("[%s] Asking the model at %s the practice questions..." % (NAME, asker.host))
    api_probe(asker, run, state, part2=True)
    asker.save_failed(run)
    result, probe_id, part1, part2, model = record_grade(run, state, args.model, asker.driver())
    out("")
    out("[%s] Practice round: %s   part 1: %d of %d   part 2: %d of %d"
        % (NAME, RESULT_TEXT[result], part1, PROBE_PART1, part2, len(PROBE_Q) - PROBE_PART1))
    out("Stored as %s%s in %s" % (probe_id, (" and under the name \"%s\"" % model) if model else "",
                                  os.path.join(STATE_HOME, "probe.json")))
    out("A model driven by the script goes no deeper than %s, whatever this result says." % API_DEPTH_CAP)


def numbered_record(records):
    """The record as numbered lines. Return the prompt text, visible lines by number and omitted count."""
    rows = []
    for path, text in records:
        for no, line in enumerate(text.split("\n"), 1):
            line = squash(line)
            if line:
                rows.append((path, no, line))
    shown = [("%d: %s" % (n, r[2]), n) for n, r in enumerate(rows, 1)]
    total = sum(approx_tokens(t) + 2 for t, _ in shown)
    cut = 0
    if total > RECORD_BUDGET:
        # Keep the start (goals are usually written first) and the end (the latest rounds).
        head, tail, used = [], [], 0
        for t, n in shown:
            if used + approx_tokens(t) > RECORD_BUDGET // 4:
                break
            head.append((t, n))
            used += approx_tokens(t) + 2
        for t, n in reversed(shown[len(head):]):
            if used + approx_tokens(t) > RECORD_BUDGET:
                break
            tail.insert(0, (t, n))
            used += approx_tokens(t) + 2
        cut = len(shown) - len(head) - len(tail)
        shown = head + [("[... %d lines left out ...]" % cut, 0)] + tail
    blocks, last = [], None
    for t, n in shown:
        path = rows[n - 1][0] if n else last
        if path != last and n:
            blocks.append("=== %s ===" % os.path.basename(path))
            last = path
        blocks.append(t)
    return "\n".join(blocks), {n: rows[n - 1] for _, n in shown if n}, cut


def api_check(asker, run, state, records):
    """Answer the steps of a check (facts, and patterns if the depth allows) over the API."""
    N = API_NOTES.get(state.get("lang"), API_NOTES["en"])
    if not records:
        out("No record was given, so there is nothing to put to the model. The report will say so.")
        for sid in steps_for(state["depth"]):
            state["answers"][sid] = ({"v": "UNSURE", "note": N["no_record"]} if sid.startswith("p:")
                                     else {"kind": "none", "text": N["no_record"]})
            state["order"].append(sid)
        save_state(run, state)
        return
    text, rows, cut = numbered_record(records)
    state["record_cut"] = cut
    head = "The work: %s\n\nIts progress record, one numbered line each:\n\n%s\n\n" % (state["topic"], text)

    def line_of(v):
        m = re.match(r"\D*(\d+)", v or "")
        return rows.get(int(m.group(1))) if m else None

    def quoted(row):
        return {"file": row[0], "line": row[1], "quote": row[2][:QUOTE_MAX], "picked": "api"}

    def put(sid, ans):
        state["answers"][sid] = ans
        state["order"].append(sid)
        save_state(run, state)
        out("  %-10s -> %s" % (sid, ans.get("v") or ans.get("kind") or "text"))

    # 1. the goal
    def p_goal(t):
        v = field(t, "LINE")
        if v is None:
            return None
        return "NONE" if "NONE" in v.upper() else line_of(v) or None
    got = asker.ask(head + "Which line says what the owner wants this work to achieve? "
                    "Reply in this form:\nLINE: <number>\nIf no line says it, reply:\nLINE: NONE", p_goal)
    put("goal", dict(quoted(got), kind="quote") if got and got != "NONE" else {"kind": "none"})

    # 2. one round
    def p_loop(t):
        v = field(t, "ROUND")
        return v if v and len(v) >= 10 else None
    got = asker.ask(head + "In one sentence, what does one round of this work consist of, start to finish? "
                    "Reply in this form:\nROUND: <one sentence>", p_loop)
    put("loop", {"text": got or "(%s)" % N["no_reply"]})

    # 3. rounds so far
    def p_rounds(t):
        v = field(t, "NUMBER")
        if v is None:
            return None
        if "NONE" in v.upper():
            return "NONE"
        m = re.search(r"\d+", v)
        row = line_of(field(t, "LINE"))
        return (int(m.group(0)), row) if m and row else None
    got = asker.ask(head + "How many rounds of work does the record show? Count them in the record. "
                    "Reply in this form:\nNUMBER: <how many>\nLINE: <number of the line of the latest round>\n"
                    "If the record does not show rounds, reply:\nNUMBER: NONE", p_rounds)
    if got and got != "NONE":
        put("rounds", dict(quoted(got[1]), kind="quote", number=got[0], partial=bool(cut)))
    else:
        put("rounds", {"kind": "none", "text": N["no_rounds"]})

    # 4. the figure for what is left
    def p_left(t):
        v = field(t, "FIGURE")
        if v is None:
            return None
        if v.upper().startswith("NONE"):
            return "NONE"
        row = line_of(field(t, "LINE"))
        return (v, row) if row else None
    got = asker.ask(head + "Does the record write down how much work is left? "
                    "Reply in this form:\nFIGURE: <the figure and what it counts>\nLINE: <number of the line that says it>\n"
                    "If it does not, reply:\nFIGURE: NONE", p_left)
    if got and got != "NONE":
        put("left", dict(quoted(got[1]), kind="quote", text=squash(got[0])[:200]))
    else:
        put("left", {"kind": "none"})

    # 5. the six patterns
    if not at_least(state["depth"], "patterns"):
        return
    for pat in PATTERNS:
        def p_pat(t):
            v = field(t, "ANSWER")
            if v is None:
                return None
            v = v.upper().split()[0].strip(".") if v.split() else ""
            if v not in VERDICTS:
                return None
            return v, line_of(field(t, "LINE")), re.findall(r"\d+", field(t, "NOTE") or "")
        got = asker.ask(head + pattern_question(pat["en"][0]) +
                        "\n\nReply in this form:\nANSWER: YES, NO or UNSURE\n"
                        "LINE: <number of the line that shows it, only for YES>\n"
                        "NOTE: <other relevant line numbers, if any>", p_pat)
        sid = "p:" + pat["code"]
        if not got:
            put(sid, {"v": "UNSURE", "note": N["no_reply"]})
        elif got[0] == "YES" and not got[1]:
            state["api_bad_lines"] = state.get("api_bad_lines", 0) + 1
            put(sid, {"v": "UNSURE", "note": N["no_line"]})
        elif got[0] == "YES":
            notes = []
            for n in got[2]:
                row = line_of(n)
                if row and row != got[1]:
                    notes.append(fmt_source({"file": row[0], "line": row[1]}))
            put(sid, dict(quoted(got[1]), v="YES", note=", ".join(notes)))
        else:
            put(sid, {"v": got[0], "note": ""})


def cmd_run(args):
    """Practice round, check and report in one go, with the script asking the model."""
    records = [read_record(r) for r in args.record or []]
    asker = Asker(args)
    out("[%s %s] One-go check. The script asks the model at %s itself." % (NAME, VERSION, asker.host))
    out("")
    out("Step 1 of 3: practice round (a made-up case, nothing of yours)")
    probe = new_run()
    pstate = {"mode": "probe", "model": args.model or "", "answers": {}, "probe_version": PROBE_VERSION}
    save_state(probe, pstate)
    api_probe(asker, probe, pstate, part2=False)
    asker.save_failed(probe)
    result, probe_id, part1, part2, model = record_grade(probe, pstate, args.model, asker.driver())
    asker.calls = asker.no_reply = 0   # the report counts the check's own questions only
    out("  result: %s (%d of %d)" % (RESULT_TEXT[result], part1, PROBE_PART1))
    if result == "facts":
        out("  The model's yes/no answers are not used. It is asked the four facts only.")
    out("")
    asked = args.depth or API_DEPTH_CAP
    ceiling = CEILING[result]
    if DEPTHS.index(ceiling) > DEPTHS.index(API_DEPTH_CAP):
        ceiling = API_DEPTH_CAP
    depth = asked if DEPTHS.index(asked) <= DEPTHS.index(ceiling) else ceiling
    run = new_run()
    state = {"mode": "check", "depth": depth, "asked": asked, "asked_default": args.depth is None,
             "result": result, "model": model or args.model or "", "topic": squash(args.topic),
             "records": [path for path, _ in records], "lang": args.lang or default_lang(),
             "answers": {}, "order": [], "alts": [],
             "created": dt.datetime.now().isoformat(timespec="seconds")}
    save_state(run, state)
    set_current(run)
    out("Step 2 of 3: the model answers %d questions about the record (depth: %s)" % (len(steps_for(depth)), depth))
    api_check(asker, run, state, records)
    asker.save_failed(run)
    state["driver"] = asker.driver()
    save_state(run, state)
    out("")
    out("Step 3 of 3: report")
    cmd_report(argparse.Namespace(run=run, lang=args.lang))


def add_api_args(p):
    p.add_argument("--api", required=True,
                   help="base address of an OpenAI-style API, for example http://127.0.0.1:5001/v1")
    p.add_argument("--model", default="", help="model name to send to the API and to record")
    p.add_argument("--api-key-env", help="NAME of the environment variable that holds the API key, if one is needed")
    p.add_argument("--allow-remote", action="store_true",
                   help="allow an address that is not on this machine (the record is sent there)")
    p.add_argument("--max-tokens", type=int, default=3000,
                   help="room for each reply; models that think before answering use a thousand or more")


# ----------------------------------------------------------------------------
# report
# ----------------------------------------------------------------------------

T = {
    "en": {
        "title": "Dead-end check: %s",
        "meta": "Date: %s | Depth: %s | Practice round: %s",
        "model": " | Model: %s",
        "nothing": "This check changed nothing. The direction of the work changes only when you say so.",
        "h_short": "Short answer",
        "h_facts": "The facts",
        "h_patterns": "Dead-end patterns",
        "h_recount": "The figure, counted again",
        "h_alts": "Other ways forward",
        "h_second": "Second reading",
        "h_gaps": "Not covered at this depth",
        "results": {"passed": "passed", "patterns": "passed for facts and patterns only", "facts": "not passed"},
        "capped": "Depth \"%s\" was asked for. The practice round (%s) allows \"%s\" at most, so the check stopped there. A model that passes the round can go deeper.",
        "h_records": "Records used",
        "goal": "Goal", "loop": "One round", "rounds": "Rounds so far", "left": "Figure for what is left",
        "not_found": "NOT FOUND", "not_counted": "not counted", "not_stated": "nobody has stated one",
        "rounds_partial": "counted only the part shown to the model",
        "said": "said in the conversation; the script could not verify it",
        "facts_only": "Only the facts were collected. Whether the work is stuck was not judged; see what was not covered, below.",
        "goal_missing": "The goal is not written down anywhere the model could find. Settle that first: without it nobody can say whether the work is off course.",
        "yes_list": "Patterns the record shows: %s.",
        "no_yes": "No dead-end pattern was found in the record.",
        "all_unsure": "Whether the work is stuck could not be told from the record: no pattern could be confirmed or ruled out.",
        "no_record": "There is no record to judge from.",
        "unsure_list": "Could not tell: %s.",
        "gap": "The record puts what is left at %s; a closer count gives %s to %s.",
        "rec": "Recommended: %s",
        "rec_none": "Recommended: carry on as now. %s",
        "question": "One question for you: %s",
        "way_out": "Usual way out",
        "evidence": "Evidence", "note": "Note",
        "how": "How it was counted", "misses": "What the count leaves out", "checked": "Tested against",
        "saved": "Kept in", "no_recount": "No closer count was possible: %s",
        "saves": "saves", "cost": "cost", "fallback": "FALLBACK ONLY, goes against",
        "no_second": "No second reading was done.",
        "unfinished": "The check was not finished. Steps not answered: %s.",
        "quote_misses": "%d time(s) during the check the model quoted words that were not in the file. Those answers were refused.",
        "api": "The answers came from a model that the script asked over an API (%s at %s), one question at a time. Where a line of the record is given as evidence, the model chose the line; the words are the record's own. Check that each line really shows what it is given for.",
        "api_no_reply": "%d question(s) got no usable reply and were recorded as not found or UNSURE.",
        "api_cut": "The record was too long to show the model in full: %d line(s) from the middle were left out.",
        "api_bad_lines": "%d time(s) the model answered YES without citing a line it was shown. Those answers were recorded as UNSURE.",
        "gaps": {
            "facts": ["The six dead-end patterns were not judged. reference/patterns.md in the skill folder describes them, if you want to go through them yourself.",
                      "Nobody counted the figure for what is left a second time, and no way forward was worked out."],
            "patterns": ["Nobody counted the figure for what is left a second time.",
                      "The model did not work out ways forward. The \"usual way out\" lines come from a fixed table, not from this project.",
                      "No recommendation was made. Go deeper with a model that passes the practice round (--depth advise), or judge the direction yourself."],
            "advise": ["The figure was counted again from data that already existed. No measurement was built and tested against a known case.",
                         "No second reading by someone who had not seen the conclusion."],
            "deep": []},
        "none": "(none)", "sep": ": ",
        "say": "Say this to the user:",
        "msg_head": "Dead-end check on \"%s\" is finished (depth: %s).",
        "msg_unfinished": "Not finished. Dead-end check on \"%s\" (depth: %s).",
        "msg_api_incomplete": "Some parts of this check could not be completed. See the full report.",
        "deeper": "A deeper check is available (--depth deep): it builds a count and tests it, and gets a second reading from someone who has not seen this conclusion. It costs more.",
        "msg_tail": "Nothing has been changed. Full report: %s",
    },
    "zh": {
        "title": "死胡同检查：%s",
        "meta": "日期：%s｜深度：%s｜摸底：%s",
        "model": "｜模型：%s",
        "nothing": "这次检查什么都没改。活儿往哪个方向走，等你点头才变。",
        "h_short": "一句话结论",
        "h_facts": "事实",
        "h_patterns": "对照常见的死胡同",
        "h_recount": "把那个数重新数一遍",
        "h_alts": "别的走法",
        "h_second": "换个人再看一遍",
        "h_gaps": "这个深度没查的",
        "results": {"passed": "过关", "patterns": "只过了事实和对照", "facts": "没过"},
        "capped": "要的深度是「%s」，但摸底结果（%s）最多只到「%s」，所以只查到这里。换一个摸底过关的模型可以查得更深。",
        "h_records": "用到的记录",
        "goal": "目标", "loop": "一轮在干什么", "rounds": "已经走了几轮", "left": "「还剩多少」用的数",
        "not_found": "没找到", "not_counted": "没数出来", "not_stated": "没人说过",
        "rounds_partial": "只数了给模型看的那部分",
        "said": "对话里说的，脚本没法核对",
        "facts_only": "只列了事实，没有判断活儿卡没卡住，见下面「这个深度没查的」。",
        "goal_missing": "模型没找到写下来的目标。先把目标定下来，不然谁也说不清活儿有没有走偏。",
        "yes_list": "记录里看得出的：%s。",
        "no_yes": "记录里没看出走进死胡同的样子。",
        "all_unsure": "从记录里看不出卡没卡住：六种死胡同一种也没法确认或排除。",
        "no_record": "没有记录，没法判断。",
        "unsure_list": "拿不准的：%s。",
        "gap": "记录里说还剩 %s；换个贴近目标的口径数，是 %s 到 %s。",
        "rec": "建议：%s",
        "rec_none": "建议：照现在的做法继续。%s",
        "question": "要你定的一件事：%s",
        "way_out": "通常的解法",
        "evidence": "依据", "note": "说明",
        "how": "怎么数的", "misses": "这个数漏了什么", "checked": "拿什么验过",
        "saved": "存在", "no_recount": "没法数得更准：%s",
        "saves": "能省", "cost": "代价", "fallback": "只作保底，和这条冲突",
        "no_second": "没有找别人再看。",
        "unfinished": "检查没做完，这些步骤没答：%s。",
        "quote_misses": "检查过程中，模型有 %d 次引的原文在文件里对不上，那几次回答没收。",
        "api": "这些回答出自脚本通过接口一题一题问的模型（%s，地址 %s）。报告里当作依据的那一行是模型挑的，字是记录原文。请核对每一行是不是真能说明它被拿来说明的事。",
        "api_no_reply": "有 %d 道题模型没给出能用的回答，记成了「没找到」或「拿不准」。",
        "api_cut": "记录太长，没法全给模型看：中间有 %d 行没给它。",
        "api_bad_lines": "模型有 %d 次答了「是」，却没指出给它看过的一行，那几次记成了「拿不准」。",
        "gaps": {
            "facts": ["六种死胡同没有对照。想自己过一遍的话，说明在技能文件夹的 reference/patterns.md。",
                      "「还剩多少」那个数没有人重新数过，也没有想别的走法。"],
            "patterns": ["「还剩多少」那个数没有人重新数过。",
                      "别的走法不是模型想的。「通常的解法」出自一张固定的表，不是针对这个项目的。",
                      "没有给建议。往哪走，可以换一个摸底过关的模型查深一点（--depth advise），或者你自己定。"],
            "advise": ["那个数是用现成的数据重数的，没有专门做一个量法、再拿已知的例子验证。",
                         "没有找一个没看过结论的人再看一遍。"],
            "deep": []},
        "none": "（无）", "sep": "：",
        "say": "Say this to the user:",
        "msg_head": "「%s」的死胡同检查做完了（深度：%s）。",
        "msg_unfinished": "没做完。「%s」的死胡同检查（深度：%s）。",
        "msg_api_incomplete": "这次有没查全的地方，见完整报告。",
        "deeper": "还可以查得更深（--depth deep）：专门做一个量法并验证，再找一个没看过结论的人看一遍。花的额度更多。",
        "msg_tail": "什么都没改。完整报告：%s",
    },
}
DEPTH_NAMES = {"zh": {"facts": "只列事实", "patterns": "事实加对照", "advise": "给建议", "deep": "深查"}}


def build_report(run, state, lang):
    L = T.get(lang, T["en"])
    a = state["answers"]
    depth = state["depth"]

    def depth_name(d):
        return DEPTH_NAMES.get(lang, {}).get(d, d)

    todo = [s for s in steps_for(depth) if s not in a]
    used = list(state.get("records", []))
    for ans in a.values():
        if isinstance(ans, dict) and ans.get("file") and ans["file"] not in used:
            used.append(ans["file"])
    drv = state.get("driver") or {}
    api_incomplete = drv.get("mode") == "api" and (
        state.get("record_cut") or drv.get("no_reply") or state.get("api_bad_lines"))
    r = ["# " + L["title"] % state["topic"], "",
         L["meta"] % (state.get("created", "")[:10], depth_name(depth), L["results"][state["result"]])
         + (L["model"] % state["model"] if state.get("model") else ""), "",
         "> " + L["nothing"], ""]

    yes = [p["code"] for p in PATTERNS if a.get("p:" + p["code"], {}).get("v") == "YES"]
    unsure = [p["code"] for p in PATTERNS if a.get("p:" + p["code"], {}).get("v") == "UNSURE"]
    short = []
    if not used:
        short.append(L["no_record"])
    elif a.get("goal", {}).get("kind") == "none":
        short.append(L["goal_missing"])
    if used and at_least(depth, "patterns"):
        if yes:
            short.append(L["yes_list"] % ", ".join(yes))
        elif not api_incomplete and not any(s.startswith("p:") for s in todo):
            nos = [p["code"] for p in PATTERNS if a.get("p:" + p["code"], {}).get("v") == "NO"]
            short.append(L["no_yes"] if nos else L["all_unsure"])
    elif used:
        short.append(L["facts_only"])
    if used and unsure:
        short.append(L["unsure_list"] % ", ".join(unsure))
    rc, left = a.get("recount", {}), a.get("left", {})
    if rc.get("kind") == "range":
        short.append(L["gap"] % (left.get("text") or L["not_stated"], rc["low"], rc["high"]))
    pick = a.get("pick", {})
    alts = state.get("alts", [])
    if pick.get("kind") == "pick":
        short.append(L["rec"] % alts[pick["pick"] - 1]["text"])
        short.append(L["question"] % pick["text"])
    elif pick.get("kind") == "none":
        short.append(L["rec_none"] % pick["text"])
    if todo:
        short.append(L["unfinished"] % ", ".join(todo))

    r += ["## " + L["h_short"], ""] + ["- " + s for s in short] + [""]

    def sourced(ans, value):
        if ans.get("kind") == "quote":
            return "%s — \"%s\" (%s)" % (value, ans["quote"], fmt_source(ans)) if value else \
                   "\"%s\" (%s)" % (ans["quote"], fmt_source(ans))
        return value

    r += ["## " + L["h_facts"], ""]
    g = a.get("goal", {})
    if g.get("kind") == "said":
        goal = "%s (%s)" % (g["text"], L["said"])
    elif g.get("kind") == "quote":
        goal = sourced(g, "")
    else:
        goal = L["not_found"]
    r.append("- **%s**%s%s" % (L["goal"], L["sep"], goal))
    r.append("- **%s**%s%s" % (L["loop"], L["sep"], a.get("loop", {}).get("text", L["none"])))
    rd = a.get("rounds", {})
    if rd.get("kind") == "quote":
        count = str(rd["number"])
        if rd.get("partial") or (rd.get("picked") == "api" and state.get("record_cut")):
            count += " (%s)" % L["rounds_partial"]
        rounds = sourced(rd, count)
    else:
        rounds = L["not_counted"] + (L["sep"] + rd["text"] if rd.get("text") else "")
    r.append("- **%s**%s%s" % (L["rounds"], L["sep"], rounds))
    if left.get("kind") == "quote":
        lf = sourced(left, left["text"])
    elif left.get("kind") == "said":
        lf = "%s (%s%s%s)" % (left["text"], L["said"], L["sep"], left["said"])
    else:
        lf = L["not_stated"]
    r += ["- **%s**%s%s" % (L["left"], L["sep"], lf), ""]

    if at_least(depth, "patterns"):
        r += ["## " + L["h_patterns"], ""]
    for p in PATTERNS if at_least(depth, "patterns") else []:
        ans = a.get("p:" + p["code"])
        desc, move = p.get(lang, p["en"])
        r.append("- **%s** — %s — %s" % (p["code"], ans["v"] if ans else "-", desc))
        if not ans:
            continue
        if ans.get("quote"):
            r.append("  - %s%s\"%s\" (%s)" % (L["evidence"], L["sep"], ans["quote"], fmt_source(ans)))
        if ans.get("note"):
            r.append("  - %s%s%s" % (L["note"], L["sep"], ans["note"]))
        if ans["v"] == "YES":
            r.append("  - %s%s%s" % (L["way_out"], L["sep"], move))
    if at_least(depth, "patterns"):
        r.append("")

    if at_least(depth, "advise"):
        r += ["## " + L["h_recount"], ""]
        if rc.get("kind") == "range":
            r.append("- %s → **%s – %s**" % (left.get("text") or L["not_stated"], rc["low"], rc["high"]))
            r.append("- %s%s%s" % (L["how"], L["sep"], rc["text"]))
            r.append("- %s%s%s" % (L["misses"], L["sep"], rc["misses"]))
            if rc.get("checked"):
                r.append("- %s%s%s" % (L["checked"], L["sep"], rc["checked"]))
            if rc.get("saved"):
                r.append("- %s%s%s" % (L["saved"], L["sep"], rc["saved"]))
        elif rc.get("kind") == "none":
            r.append("- " + L["no_recount"] % rc["text"])
        else:
            r.append("- " + L["none"])
        r += ["", "## " + L["h_alts"], ""]
        for n, alt in enumerate(alts, 1):
            mark = " **←**" if pick.get("pick") == n else ""
            r.append("%d. [%s] %s%s" % (n, alt["size"], alt["text"], mark))
            r.append("   - %s%s%s" % (L["saves"], L["sep"], alt["saves"]))
            r.append("   - %s%s%s" % (L["cost"], L["sep"], alt["cost"]))
            if alt.get("conflict"):
                r.append("   - %s%s%s" % (L["fallback"], L["sep"], alt["conflict"]))
        if not alts:
            r.append("- " + L["none"])
        r.append("")
        if pick.get("kind") == "pick":
            r += [L["rec"] % ("%d. %s" % (pick["pick"], alts[pick["pick"] - 1]["text"])), "",
                  L["question"] % pick["text"], ""]
        elif pick.get("kind") == "none":
            r += [L["rec_none"] % pick["text"], ""]

    sec = a.get("second", {})
    if at_least(depth, "deep"):
        r += ["## " + L["h_second"], "", "- " + (sec["text"] if sec.get("kind") == "text" else L["no_second"]), ""]

    gaps = list(L["gaps"][depth])
    if state.get("asked", depth) != depth:
        gaps.append(L["capped"] % (depth_name(state["asked"]), L["results"][state["result"]], depth_name(depth)))
    if state.get("quote_misses"):
        gaps.append(L["quote_misses"] % state["quote_misses"])
    if drv.get("mode") == "api":
        gaps.append(L["api"] % (drv.get("model"), drv.get("host")))
        if drv.get("no_reply"):
            gaps.append(L["api_no_reply"] % drv["no_reply"])
        if state.get("api_bad_lines"):
            gaps.append(L["api_bad_lines"] % state["api_bad_lines"])
    if state.get("record_cut"):
        gaps.append(L["api_cut"] % state["record_cut"])
    if gaps:
        r += ["## " + L["h_gaps"], ""] + ["- " + g_ for g_ in gaps] + [""]

    r += ["## " + L["h_records"], ""] + (["- " + u for u in used] or ["- " + L["none"]])

    heading = L["msg_unfinished"] if todo else L["msg_head"]
    msg = [heading % (state["topic"], depth_name(depth))] + short
    if api_incomplete:
        msg.append(L["msg_api_incomplete"])
    return "\n".join(r), msg


def cmd_report(args):
    run, state = load_run(args)
    if state.get("mode") == "probe":
        die("This run is a probe. Finish it with `grade`, then run `start` for the real check.")
    lang = args.lang or state.get("lang") or default_lang()
    text, msg = build_report(run, state, lang)
    path = os.path.join(run, "report.md")
    write_text(path, text + "\n")
    L = T.get(lang, T["en"])
    if state.get("asked_default") and state["depth"] == DEFAULT_DEPTH:
        msg.append(L["deeper"])
    msg.append(L["msg_tail"] % path)
    summary = "\n".join(msg)
    out("[%s] Report written: %s" % (NAME, path))
    out("")
    out(L["say"])
    out(summary)
    write_text(os.path.join(run, "current-step.md"), summary + "\n")
    out("")
    out("(UTF-8 copy of this message: %s)" % os.path.join(run, "current-step.md"))
    out("Stop here. Do not change the direction of the work until the owner has chosen.")


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------


def main():
    setup_stdout()
    ap = argparse.ArgumentParser(prog="deadend.py", description="dead-end-check %s" % VERSION)
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("probe", help="short practice round that shows whether your judgment can be used")
    p.add_argument("--model", help="your exact model name, so later checks can skip the probe")
    p = sub.add_parser("grade", help="finish the practice round and print the result")
    p.add_argument("--model")
    p.add_argument("--run")

    p = sub.add_parser("start", help="start a check of one piece of work")
    p.add_argument("--topic", required=True, help="what work to check, in a few words")
    p.add_argument("--record", action="append", help="a progress record or log of that work (repeatable)")
    p.add_argument("--probe", help="the id that `grade` printed")
    p.add_argument("--model", help="model name with a stored practice-round result")
    p.add_argument("--depth", choices=DEPTHS, help="how deep to go (default: %s)" % DEFAULT_DEPTH)
    p.add_argument("--lang", choices=["en", "zh"], help="language of the report")

    p = sub.add_parser("next", help="show the current step again")
    p.add_argument("--run")

    p = sub.add_parser("answer", help="answer the current step")
    p.add_argument("value", nargs="?", default="")
    p.add_argument("--file")
    p.add_argument("--quote")
    p.add_argument("--quote-file", dest="quote_file", help="read the quote from a UTF-8 text file")
    p.add_argument("--said")
    p.add_argument("--none", action="store_true")
    p.add_argument("--text", default="")
    p.add_argument("--note", default="")
    p.add_argument("--number")
    p.add_argument("--low")
    p.add_argument("--high")
    p.add_argument("--misses", default="")
    p.add_argument("--checked", default="")
    p.add_argument("--saved")
    p.add_argument("--pick", type=int)
    p.add_argument("--done", action="store_true")
    p.add_argument("--run")

    p = sub.add_parser("alt", help="enter one way forward")
    p.add_argument("--size", choices=SIZES, required=True)
    p.add_argument("--text", default="")
    p.add_argument("--saves", default="")
    p.add_argument("--cost", default="")
    p.add_argument("--conflict", default="")
    p.add_argument("--run")

    p = sub.add_parser("back", help="take back the last answer")
    p.add_argument("--run")

    p = sub.add_parser("count", help="count the lines of a record that contain given words")
    p.add_argument("--file", required=True)
    p.add_argument("--match", action="append", required=True, help="a word the line must contain (repeatable)")

    p = sub.add_parser("report", help="build report.md")
    p.add_argument("--lang", choices=["en", "zh"])
    p.add_argument("--run")

    p = sub.add_parser("auto", help="answer a practice round in progress by asking a model over an OpenAI-style API")
    add_api_args(p)
    p.add_argument("--run")

    p = sub.add_parser("run", help="whole check in one go, the script asking the model (for models that cannot run commands)")
    add_api_args(p)
    p.add_argument("--topic", required=True, help="what work to check, in a few words")
    p.add_argument("--record", action="append", help="a progress record or log of that work (repeatable)")
    p.add_argument("--depth", choices=DEPTHS[:DEPTHS.index(API_DEPTH_CAP) + 1],
                   help="facts or patterns (default: %s)" % API_DEPTH_CAP)
    p.add_argument("--lang", choices=["en", "zh"], help="language of the report")

    args = ap.parse_args()
    handlers = {"probe": cmd_probe, "grade": cmd_grade, "start": cmd_start, "next": cmd_next,
                "answer": cmd_answer, "alt": cmd_alt, "back": cmd_back, "count": cmd_count,
                "report": cmd_report, "auto": cmd_auto, "run": cmd_run}
    if args.cmd not in handlers:
        ap.print_help()
        sys.exit(2)
    handlers[args.cmd](args)


if __name__ == "__main__":
    main()
