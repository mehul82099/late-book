#!/usr/bin/env python3
"""late-book - which runs are late, by how much, and which route is chronic.

Record the time a bus or shuttle was due and the time it actually came.
Every run gets a delay in minutes, every route gets its on-time count and
its median delay, and a route that is late as a habit is flagged. No
dependencies, no network, no clock reads.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import date

DEFAULT_DATA = "late-book.json"
ON_TIME_MINUTES = 5
CHRONIC_MINUTES = 10


class UserError(Exception):
    """Something the person running the tool can fix."""


def empty_book():
    return {"version": 1, "runs": {}, "counters": {"run": 0}}


def load(path):
    if not os.path.exists(path):
        return empty_book()
    with open(path, "r", encoding="utf-8") as handle:
        raw = handle.read()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise UserError("error: %s is not valid JSON (%s)" % (path, exc.msg))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise UserError("error: %s is not a late-book file (version 1 expected)" % path)
    if not isinstance(data.get("runs"), dict):
        raise UserError("error: %s has no 'runs' section" % path)
    counters = data.get("counters")
    if not isinstance(counters, dict):
        counters = {}
        data["counters"] = counters
    if not isinstance(counters.get("run"), int):
        counters["run"] = 0
    return data


def save(path, data):
    directory = os.path.dirname(os.path.abspath(path)) or "."
    handle_fd, tmp = tempfile.mkstemp(prefix=".late-book-", dir=directory)
    try:
        with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def parse_date(text, what):
    if not DATE_RE.match(text or ""):
        raise UserError("error: %s needs a date as YYYY-MM-DD, got %r" % (what, text))
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise UserError("error: %s is not a real date: %r" % (what, text))


def parse_time(text, what):
    match = TIME_RE.match((text or "").strip())
    if not match:
        raise UserError("error: %s needs a 24-hour time as HH:MM, got %r" % (what, text))
    return int(match.group(1)) * 60 + int(match.group(2))


def minutes_text(minutes):
    if minutes > 0:
        return "%d min late" % minutes
    if minutes < 0:
        return "%d min early" % -minutes
    return "on time"


def plural(count, word, many=None):
    return "%d %s" % (count, word if count == 1 else (many or word + "s"))


def delay_minutes(run):
    due = parse_time(run["due"], "--due")
    at = parse_time(run["at"], "--at")
    delay = at - due
    if delay < -720:
        delay += 1440
    return delay


def median(values):
    if not values:
        return 0
    ordered = sorted(values)
    count = len(ordered)
    middle = count // 2
    if count % 2:
        return ordered[middle]
    return int((ordered[middle - 1] + ordered[middle]) / 2.0 + 0.5)


def average(values):
    if not values:
        return 0
    total = sum(values)
    if total >= 0:
        return int(total / float(len(values)) + 0.5)
    return -int((-total) / float(len(values)) + 0.5)


def cmd_run(data, args):
    route = (args.route or "").strip()
    if not route:
        raise UserError("error: a run needs a route name")
    on = parse_date(args.on, "--on")
    due = parse_time(args.due, "--due")
    at = parse_time(args.at, "--at")
    run = {
        "route": route,
        "on": on.isoformat(),
        "due": "%02d:%02d" % (due // 60, due % 60),
        "at": "%02d:%02d" % (at // 60, at % 60),
        "note": (args.note or "").strip(),
    }
    delay = delay_minutes(run)
    data["counters"]["run"] += 1
    run_id = "r%d" % data["counters"]["run"]
    data["runs"][run_id] = run
    return [
        "%s %s on %s: due %s, arrived %s, %s"
        % (run_id, route, on.isoformat(), run["due"], run["at"], minutes_text(delay))
    ]


def cmd_report(data, args):
    start = parse_date(args.start, "--from")
    end = parse_date(args.end, "--to")
    if end < start:
        raise UserError("error: --to %s is before --from %s" % (end.isoformat(), start.isoformat()))
    rows = []
    for run_id, run in data["runs"].items():
        on = date.fromisoformat(run["on"])
        if start <= on <= end:
            rows.append((on, run_id, run))
    if not rows:
        return ["report %s to %s: no runs in this range" % (start.isoformat(), end.isoformat())]
    rows.sort(key=lambda row: (row[0], row[1]))
    lines = ["report %s to %s" % (start.isoformat(), end.isoformat())]
    routes = {}
    for on, run_id, run in rows:
        delay = delay_minutes(run)
        note = ("  " + run["note"]) if run["note"] else ""
        lines.append(
            "  %s %s %s: due %s, arrived %s, %s%s"
            % (run_id, on.isoformat(), run["route"], run["due"], run["at"], minutes_text(delay), note)
        )
        routes.setdefault(run["route"], []).append(delay)
    lines.append("by route")
    for route in sorted(routes):
        delays = routes[route]
        on_time = len([d for d in delays if d <= ON_TIME_MINUTES])
        late = len(delays) - on_time
        med = median(delays)
        flag = "  CHRONIC" if med > CHRONIC_MINUTES else ""
        lines.append(
            "  %s: %s, %s on time, %s, average %s, median %s, worst %s%s"
            % (
                route,
                plural(len(delays), "run"),
                on_time,
                plural(late, "late", "late"),
                minutes_text(average(delays)),
                minutes_text(med),
                minutes_text(max(delays)),
                flag,
            )
        )
    every = [delay_minutes(run) for _, _, run in rows]
    on_time = len([d for d in every if d <= ON_TIME_MINUTES])
    lines.append(
        "%s, %s on time, %s, average %s, worst %s"
        % (
            plural(len(every), "run"),
            on_time,
            plural(len(every) - on_time, "late", "late"),
            minutes_text(average(every)),
            minutes_text(max(every)),
        )
    )
    return lines


def build_parser():
    parser = argparse.ArgumentParser(
        prog="late-book",
        description="Which runs are late, by how much, and which route is chronic.",
    )
    parser.add_argument("--data", default=DEFAULT_DATA, help="path to the book (default %s)" % DEFAULT_DATA)
    sub = parser.add_subparsers(dest="command")

    run = sub.add_parser("run", help="record one run: route, date, time due, time it came")
    run.add_argument("route")
    run.add_argument("--on", required=True)
    run.add_argument("--due", required=True, help="time it was due, HH:MM")
    run.add_argument("--at", required=True, help="time it actually came, HH:MM")
    run.add_argument("--note")
    run.set_defaults(func=cmd_run)

    report = sub.add_parser("report", help="delays per run and per route")
    report.add_argument("--from", dest="start", required=True)
    report.add_argument("--to", dest="end", required=True)
    report.set_defaults(func=cmd_report)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help(sys.stderr)
        return 2
    try:
        data = load(args.data)
        lines = args.func(data, args)
        if args.command == "run":
            save(args.data, data)
        for line in lines:
            print(line)
    except UserError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
