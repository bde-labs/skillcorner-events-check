# skillcorner-events-check

Catch SkillCorner open-data files that disagree with each other: bad durations and times, wrong attacking sides and broken possession links.

[![Checks](https://github.com/bde-labs/skillcorner-events-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/skillcorner-events-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/skillcorner-events-check skillcorner-events-check --match MATCH.json --events EVENTS.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/skillcorner-events-check
skillcorner-events-check --match MATCH.json --events EVENTS.csv

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/skillcorner-events-check.git && cd skillcorner-events-check
python3 -B -m skillcorner_events_check --match samples/1000_match.json --events samples/1000_dynamic_events_bad.csv
python3 -B -m skillcorner_events_check --match samples/1000_match.json --events samples/1000_dynamic_events.csv --phases samples/1000_phases_of_play.csv --index samples/matches.json
bash check
```

Output of `python3 -B -m skillcorner_events_check --match samples/1000_match.json --events samples/1000_dynamic_events_bad.csv` (exit code 1):

```text
samples/1000_match.json - rate info: 10 frames per second: duration_minutes equals duration_frames / 600 to within 0.006 in 2 of 2 periods
samples/1000_dynamic_events_bad.csv 2 duration error: duration 1.5 is not (frame_end 30 - frame_start 20) / 10 = 1.0
samples/1000_dynamic_events_bad.csv 6 side error: attacking_side right_to_left but home_team_side gives left_to_right for team 22 in period 2
samples/1000_dynamic_events_bad.csv 3 assoc-missing error: associated_player_possession_event_id "9_9" names no row, not a player_possession row
samples/1000_dynamic_events_bad.csv - physical-earlier info: 1 of 2 on_ball_engagement rows have frame_physical_start before frame_start; their duration and time_start are measured from frame_physical_start
samples/1000_dynamic_events_bad.csv - outside info: 2 of 12 start and end positions lie beyond half the pitch length 52.5 or half the width 34; largest overshoot x 0.5 m on line 6, y 1 m on line 6
samples/1000_dynamic_events_bad.csv - events info: 6 event rows read (player_possession 2, off_ball_run 1, passing_option 1, on_ball_engagement 2); 3 associated possessions checked
result errors=3 warnings=0 infos=4
not checked: whether the files are right about the match; how well anyone played; tracking data; scores, subtypes and other columns; player names. SkillCorner's files and documentation win.
```

An offline checker for one saved match in SkillCorner's open-data format: the match file
(`{id}_match.json`), the dynamic events file (`{id}_dynamic_events.csv`), and optionally the
phases-of-play file (`{id}_phases_of_play.csv`) and the `matches.json` index. It tests whether
the files agree with each other and with the documented rules.

Engineering demo. It checks that the files agree with each other, not whether they are right
about the match, and it says nothing about how well anyone played. SkillCorner's files and
documentation win. SkillCorner is the source of the format; its open-data repository is
published under the MIT licence and asks users of the data to credit SkillCorner. No
SkillCorner file is included here: the tests build tiny made-up files in memory, and
`samples/` holds the same made-up match (id 1000) for the Quickstart.

Python 3.9 or later, standard library only. It only reads the files you name. It never opens a
network connection and never writes a file.

## Run

```
python3 -B -m skillcorner_events_check [--json] --match MATCH.json --events EVENTS.csv [--phases PHASES.csv] [--index MATCHES.json]
```

Each finding is one line: `<file> <line> <check> <severity>: <message>`. `<line>` is the line
number in a CSV file (line 1 is the header), or `-` for a whole file. At most 10 findings are
shown for each file and check; the rest are counted in a `more not shown` line. The output ends
with `result errors=<n> warnings=<n> infos=<n>` and a line that says what is not checked.
`--json` prints the same report as JSON. Player ids are printed; player names never are.

Exit codes: 0 when there is no error, 1 when there is at least one error, 2 for a usage or
input error (a missing file, a file that is not UTF-8, a match or index file that is not JSON).

## Checks

Match file and index:
- `layout` (error): a missing key or a key of the wrong type in the match file. Nothing else is
  checked then. A `layout` error in the index skips only the index check.
- `period` (error): a period's `duration_frames` is not `end_frame - start_frame`.
- `rate` (error, or info when it holds): every period's `duration_minutes` must equal
  `duration_frames / 600` to within 0.006, which is 10 frames per second. On an error,
  durations and times are not checked.
- `index-mismatch` (error): the index has no entry for the match, or disagrees on the home team
  id, the away team id or `date_time`.

Events file (and the same rules for phases where they apply):
- `layout` (error): a missing or repeated header column, a row with the wrong number of cells,
  or a cell that does not match its column's exact form. That row is then skipped.
- `match-id`, `event-id-dup`, `frame-order`, `out-of-period`, `team` (errors): the match id, a
  repeated `event_id`, `frame_end` below `frame_start`, frames outside the row's period, a team
  that is neither team.
- `player-not-in-match` (warning): a `player_id` that is not in the match file's players list,
  once per player with the row count.
- `duration` and `time` (errors): times are whole tenths of a second, so they are compared
  exactly. `duration` must be `(frame_end - start) / 10` and `time_start` / `time_end` must be
  `00:00.0` (period 1) or `45:00.0` (period 2) plus the frames since the period's
  `start_frame` / 10. For `on_ball_engagement` rows the start is `frame_physical_start`, because
  the physical effort is measured from it; for every other row it is `frame_start`. A filled
  `frame_physical_start` on any other row is a `physical-start` error, and `duration` and `time`
  are still checked from `frame_start`.
- `physical-start` (error): `frame_physical_start` blank or above `frame_start` on an
  engagement, or filled on any other row. `physical-earlier` (info) counts the engagements whose
  physical start is earlier.
- `assoc-missing` and `assoc-frames` (errors): `associated_player_possession_event_id` must name
  a `player_possession` row; the associated start frame must equal that row's `frame_start`, and
  for engagements the associated end frame must equal its `frame_end`.
- `side` (error): `attacking_side` must be what `home_team_side` gives for the team and period.
- `position` (error): one coordinate of a start or end position is blank and the other is not.
- `outside` (info): positions beyond half the pitch length or width, with the largest overshoot.
  The data's own notes say event positions are not scaled to a standard pitch, so this is
  reported, not judged.
- Phases only: `phase-index` (error) for an index that does not run 0, 1, 2, ...;
  `phase-overlap` (error) for a phase that starts before the previous one ends;
  `phase-out-of-period` (warning) for a phase not inside its period's frames.

## Test

```
bash check
```

## Contributing

Bug reports, new made-up match files and rule corrections that cite the SkillCorner open-data documentation are welcome.
Open an issue at https://github.com/bde-labs/skillcorner-events-check/issues or start a thread at https://github.com/bde-labs/skillcorner-events-check/discussions.
Run `bash check` before you send a pull request; it must exit 0.
