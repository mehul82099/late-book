# late-book

Which runs are late, by how much, and which route is late as a habit: the time a bus or shuttle was due against the time it actually came, per run and per route.

One JSON file, one Python file, no dependencies, no network, and no clock reads.

## The problem

Razorpay's Fix My Itch list carries this one in **Transportation**: "Why don't parents get real-time visibility when school buses run late?", itch score 75.6. Checked on the live list on **2026-12-23** (`razorpay.com/m/fix-my-itch`, ALL PROBLEMS, Transportation filter).

The list is curated by Razorpay from what people submitted. The score is theirs, not a demand survey, and this repo does not claim the problem is big or that anyone asked for this tool.

Live tracking needs a GPS unit in the bus and an app on the phone. This tool does the part that needs neither: it writes down what actually happened, run by run, and turns it into a pattern you can take to the school or the transport office. "Route 4 is late 3 days out of 5, median 11 minutes, worst 26" is a different conversation from "the bus was late again today".

## What it does

| Command | What it records |
| --- | --- |
| `run ROUTE --on DATE --due HH:MM --at HH:MM [--note TEXT]` | one run: the route, the day, the time it was due, the time it came |
| `report --from DATE --to DATE` | every run in the range, then each route's record |

Nothing else: no GPS, no live tracking, no app, no messages, no timetables.

## Quick start

Run in a folder of its own; the book is `late-book.json` there.

```
$ python3 late_book.py run "Route 4" --on 2026-12-14 --due 07:15 --at 07:18
r1 Route 4 on 2026-12-14: due 07:15, arrived 07:18, 3 min late
$ python3 late_book.py run "Route 4" --on 2026-12-15 --due 07:15 --at 07:34
r2 Route 4 on 2026-12-15: due 07:15, arrived 07:34, 19 min late
$ python3 late_book.py run "Route 4" --on 2026-12-16 --due 07:15 --at 07:26
r3 Route 4 on 2026-12-16: due 07:15, arrived 07:26, 11 min late
$ python3 late_book.py run "Route 4" --on 2026-12-17 --due 07:15 --at 07:12
r4 Route 4 on 2026-12-17: due 07:15, arrived 07:12, 3 min early
$ python3 late_book.py run "Route 4" --on 2026-12-18 --due 07:15 --at 07:41 --note "no message from the driver"
r5 Route 4 on 2026-12-18: due 07:15, arrived 07:41, 26 min late
$ python3 late_book.py run "Route 7" --on 2026-12-14 --due 08:00 --at 08:02
r6 Route 7 on 2026-12-14: due 08:00, arrived 08:02, 2 min late
$ python3 late_book.py run "Route 7" --on 2026-12-15 --due 08:00 --at 08:03
r7 Route 7 on 2026-12-15: due 08:00, arrived 08:03, 3 min late
$ python3 late_book.py run "Route 7" --on 2026-12-16 --due 08:00 --at 08:05
r8 Route 7 on 2026-12-16: due 08:00, arrived 08:05, 5 min late
$ python3 late_book.py run "Route 7" --on 2026-12-17 --due 08:00 --at 08:01
r9 Route 7 on 2026-12-17: due 08:00, arrived 08:01, 1 min late
$ python3 late_book.py run "Route 7" --on 2026-12-18 --due 08:00 --at 08:09
r10 Route 7 on 2026-12-18: due 08:00, arrived 08:09, 9 min late
$ python3 late_book.py report --from 2026-12-14 --to 2026-12-18
report 2026-12-14 to 2026-12-18
  r1 2026-12-14 Route 4: due 07:15, arrived 07:18, 3 min late
  r6 2026-12-14 Route 7: due 08:00, arrived 08:02, 2 min late
  r2 2026-12-15 Route 4: due 07:15, arrived 07:34, 19 min late
  r7 2026-12-15 Route 7: due 08:00, arrived 08:03, 3 min late
  r3 2026-12-16 Route 4: due 07:15, arrived 07:26, 11 min late
  r8 2026-12-16 Route 7: due 08:00, arrived 08:05, 5 min late
  r4 2026-12-17 Route 4: due 07:15, arrived 07:12, 3 min early
  r9 2026-12-17 Route 7: due 08:00, arrived 08:01, 1 min late
  r10 2026-12-18 Route 7: due 08:00, arrived 08:09, 9 min late
  r5 2026-12-18 Route 4: due 07:15, arrived 07:41, 26 min late  no message from the driver
by route
  Route 4: 5 runs, 2 on time, 3 late, average 11 min late, median 11 min late, worst 26 min late  CHRONIC
  Route 7: 5 runs, 4 on time, 1 late, average 4 min late, median 3 min late, worst 9 min late
10 runs, 6 on time, 4 late, average 8 min late, worst 26 min late
```

## What the numbers mean

- **Late** is more than 5 minutes after the due time; anything up to 5 minutes counts as on time. That is this tool's rule, not the school's.
- **Early** is a negative delay and it is kept, because a bus that leaves before its time is its own problem.
- **Average and median** are both shown on purpose. One 26-minute day drags the average; the median says what a normal day looks like.
- **CHRONIC** is a route whose median delay is more than 10 minutes. Again this tool's rule, chosen so that one bad morning does not flag a route.
- **Overnight runs**: if the arrival time is more than 12 hours before the due time, it is read as after midnight. A 23:50 due with a 00:10 arrival is 20 minutes late.

Every report takes `--from` and `--to`, so the same book gives the same numbers later. The tool never reads the clock; a missing time is an error, not now.

## Limits

- It records what you type. The due time is the timetable you were given, and the arrival time is when you saw the bus, not when it reached the school gate.
- No live tracking, no ETA, no notification. It is a record for after the fact, and the README does not pretend otherwise.
- Minutes only, no seconds. A bus 4 minutes 50 seconds late is written as 4.
- One timezone, no daylight saving, no date-time arithmetic beyond the overnight rule above.
- One JSON file, one person at a time. No locking, no encryption, no history, no undo beyond your own copy.
- Durability is limited to what is tested here: a write goes to a temporary file in the same folder and is then swapped in, so a failed write leaves the old book intact. There is no backup.
- Dates are `YYYY-MM-DD` and times are 24-hour `HH:MM`, nothing else.
- Python 3.9 or newer. No third-party packages.

## Landscape, checked 2026-12-23

None of these were installed, tested or compared; they are what a search for this problem turns up, so that nobody mistakes this repo for the only option.

- **School bus tracking apps for India**: Skolbuzz, MyBuz, Schoolites, Smart Bus 360, Yellow School Bus. Live GPS on the bus, ETAs and pickup alerts for parents, usually sold to the school rather than the parent.
- **Transport management modules** inside school ERPs, such as Inkwelly's, which add bus routes and attendance.

Those answer "where is the bus right now". This repo answers "how late has this route actually been, over the last weeks", which is the question a live map cannot answer.

## Tests

```
python -m unittest -v
```

19 tests, standard library only. They cover run records, late, early and on-time wording, 24-hour time validation, impossible times, the overnight rule, notes, per-route summaries with the chronic flag, the totals line, median with an even count, range filtering and reversed ranges, and a failed atomic replace leaving the old book intact with no temporary file behind.

CI runs the same suite on ubuntu-24.04 and windows-latest with Python 3.9 and 3.13.

## License

MIT. Copyright (c) 2026 Mehul Jhabak.
