"""Tests for skillcorner-events-check. Every file is made up and lives in memory."""
import copy
import io
import json
import unittest
from typing import Any, Dict, List, Optional, Tuple

from skillcorner_events_check.cli import FOOTER, USAGE, main
from skillcorner_events_check.model import MAX_SHOWN
from skillcorner_events_check.read import InputError

EVENT_HEADER = [
    "event_id", "match_id", "frame_start", "frame_end", "frame_physical_start",
    "time_start", "time_end", "duration", "period", "attacking_side", "event_type",
    "player_id", "team_id", "x_start", "y_start", "x_end", "y_end",
    "associated_player_possession_event_id", "associated_player_possession_frame_start",
    "associated_player_possession_frame_end", "event_subtype",
]
PHASE_HEADER = [
    "index", "match_id", "frame_start", "frame_end", "time_start", "time_end",
    "duration", "period", "team_in_possession_id", "attacking_side", "phase_type",
]
MATCH: Dict[str, Any] = {
    "id": 1000,
    "home_team": {"id": 11},
    "away_team": {"id": 22},
    "date_time": "2025-01-01T00:00:00Z",
    "match_periods": [
        {"period": 1, "start_frame": 10, "end_frame": 110, "duration_frames": 100, "duration_minutes": 0.17},
        {"period": 2, "start_frame": 120, "end_frame": 220, "duration_frames": 100, "duration_minutes": 0.17},
    ],
    "home_team_side": ["left_to_right", "right_to_left"],
    "players": [{"id": 101}, {"id": 102}, {"id": 201}, {"id": 202}],
    "pitch_length": 105,
    "pitch_width": 68,
}
INDEX: List[Dict[str, Any]] = [
    {"id": 999, "home_team": {"id": 1}, "away_team": {"id": 2}, "date_time": "2024-01-01T00:00:00Z"},
    {"id": 1000, "home_team": {"id": 11}, "away_team": {"id": 22}, "date_time": "2025-01-01T00:00:00Z"},
]
# event_id, frame_start, frame_end, frame_physical_start, time_start, time_end, duration, period,
# attacking_side, event_type, player_id, team_id, x_start, y_start, x_end, y_end, assoc id, assoc start, assoc end
EVENTS: List[List[str]] = [
    ["1_0", "20", "30", "", "00:01.0", "00:02.0", "1.0", "1", "left_to_right", "player_possession",
     "101", "11", "0.5", "1.5", "2.0", "3.0", "", "", ""],
    ["2_0", "22", "40", "", "00:01.2", "00:03.0", "1.8", "1", "left_to_right", "off_ball_run",
     "102", "11", "1.0", "-2.0", "8.0", "-4.0", "1_0", "20", ""],
    ["3_0", "25", "28", "", "00:01.5", "00:01.8", "0.3", "1", "left_to_right", "passing_option",
     "101", "11", "3.0", "4.0", "3.5", "4.5", "1_0", "20", ""],
    ["4_0", "26", "30", "24", "00:01.4", "00:02.0", "0.6", "1", "right_to_left", "on_ball_engagement",
     "201", "22", "-1.0", "0.0", "-1.5", "0.5", "1_0", "20", "30"],
    ["5_0", "130", "140", "", "45:01.0", "45:02.0", "1.0", "2", "left_to_right", "player_possession",
     "202", "22", "53.0", "0.0", "10.0", "-35.0", "", "", ""],
    ["6_0", "135", "140", "135", "45:01.5", "45:02.0", "0.5", "2", "right_to_left", "on_ball_engagement",
     "101", "11", "9.0", "-1.0", "9.5", "-1.5", "5_0", "130", "140"],
]
# index, frame_start, frame_end, time_start, time_end, duration, period, team_in_possession_id, attacking_side
PHASES: List[List[str]] = [
    ["0", "10", "60", "00:00.0", "00:05.0", "5.0", "1", "11", "left_to_right"],
    ["1", "60", "110", "00:05.0", "00:10.0", "5.0", "1", "22", "right_to_left"],
    ["2", "120", "200", "45:00.0", "45:08.0", "8.0", "2", "11", "right_to_left"],
]
MATCH_INFO = "m.json - rate info: 10 frames per second: duration_minutes equals duration_frames / 600 to within 0.006 in 2 of 2 periods"
EARLIER_INFO = ("e.csv - physical-earlier info: 1 of 2 on_ball_engagement rows have frame_physical_start "
                "before frame_start; their duration and time_start are measured from frame_physical_start")
OUTSIDE_INFO = ("e.csv - outside info: 2 of 12 start and end positions lie beyond half the pitch length 52.5 "
                "or half the width 34; largest overshoot x 0.5 m on line 6, y 1 m on line 6")
EVENTS_INFO = ("e.csv - events info: 6 event rows read (player_possession 2, off_ball_run 1, passing_option 1, "
               "on_ball_engagement 2); 4 associated possessions checked")
PHASES_INFO = "p.csv - phases info: 3 phase rows read; 0 not inside their period"


def event_csv(rows: List[List[str]], header: Optional[List[str]] = None, match_id: str = "1000") -> bytes:
    lines = [",".join(header if header is not None else EVENT_HEADER)]
    for row in rows:
        lines.append(",".join([row[0], match_id] + row[1:] + ["x"]))
    return ("\n".join(lines) + "\n").encode("utf-8")


def phase_csv(rows: List[List[str]], match_id: str = "1000") -> bytes:
    lines = [",".join(PHASE_HEADER)]
    for row in rows:
        lines.append(",".join([row[0], match_id] + row[1:] + ["build_up"]))
    return ("\n".join(lines) + "\n").encode("utf-8")


def files(match: Any = None, events: Optional[List[List[str]]] = None,
          phases: Optional[List[List[str]]] = None, index: Any = None) -> Dict[str, bytes]:
    return {
        "m.json": json.dumps(MATCH if match is None else match).encode("utf-8"),
        "e.csv": event_csv(EVENTS if events is None else events),
        "p.csv": phase_csv(PHASES if phases is None else phases),
        "i.json": json.dumps(INDEX if index is None else index).encode("utf-8"),
    }


def run(data: Dict[str, bytes], argv: Optional[List[str]] = None) -> Tuple[int, str, str]:
    def opener(path: str) -> Any:
        if path not in data:
            raise InputError(path, "cannot read the file")
        return io.BytesIO(data[path])

    out, err = io.StringIO(), io.StringIO()
    args = argv if argv is not None else ["--match", "m.json", "--events", "e.csv",
                                          "--phases", "p.csv", "--index", "i.json"]
    code = main(args, out, err, opener)
    return code, out.getvalue(), err.getvalue()


def lines(out: str) -> List[str]:
    return [x for x in out.splitlines() if x != FOOTER and not x.startswith("result ")]


def problems(out: str) -> List[str]:
    return [x for x in lines(out) if " info: " not in x]


def events_with(**changes: Tuple[int, int, str]) -> List[List[str]]:
    rows = copy.deepcopy(EVENTS)
    for row, column, value in changes.values():
        rows[row][column] = value
    return rows


def match_with(path: List[Any], value: Any) -> Dict[str, Any]:
    match = copy.deepcopy(MATCH)
    target: Any = match
    for key in path[:-1]:
        target = target[key]
    if value is None:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return match


class MatchTests(unittest.TestCase):
    def test_clean_files_only_info(self) -> None:
        code, out, err = run(files())
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, "\n".join([MATCH_INFO, EARLIER_INFO, OUTSIDE_INFO, EVENTS_INFO, PHASES_INFO,
                                         "result errors=0 warnings=0 infos=5", FOOTER]) + "\n")

    def test_match_layout(self) -> None:
        cases = [
            ([], "the file is not a JSON object"),
            (match_with(["id"], None), "key id is missing"),
            (match_with(["id"], True), "key id is not a whole number above 0"),
            (match_with(["home_team", "id"], "11"), "key home_team.id is not a whole number above 0"),
            (match_with(["date_time"], 5), "key date_time is not a string"),
            (match_with(["match_periods"], list(reversed(MATCH["match_periods"]))),
             "key match_periods must list period 1, or periods 1 and 2, in order"),
            (match_with(["match_periods", 0, "start_frame"], -1),
             "key match_periods[0].start_frame is not a whole number of at least 0"),
            (match_with(["match_periods", 1, "duration_minutes"], "0.17"),
             "key match_periods[1].duration_minutes is not a number"),
            (match_with(["home_team_side"], ["left_to_right"]),
             "key home_team_side must hold left_to_right or right_to_left once per period"),
            (match_with(["players", 2], {"name": "x"}), "key players[2].id is missing"),
            (match_with(["pitch_width"], 0), "key pitch_width is not a number above 0"),
        ]
        for match, message in cases:
            with self.subTest(message=message):
                code, out, _ = run(files(match=match))
                self.assertEqual(code, 1)
                self.assertEqual(lines(out), ["m.json - layout error: " + message])

    def test_period_frames(self) -> None:
        match = match_with(["match_periods", 0, "duration_frames"], 99)
        match["match_periods"][0]["duration_minutes"] = 0.165
        code, out, _ = run(files(match=match))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "m.json - period error: period 1: duration_frames 99 is not end_frame 110 - start_frame 10 = 100"])
        match = match_with(["match_periods", 1, "end_frame"], 100)
        code, out, _ = run(files(match=match))
        self.assertIn("m.json - period error: period 2: end_frame 100 is below start_frame 120", problems(out))

    def test_rate_error(self) -> None:
        match = match_with(["match_periods", 1, "duration_minutes"], 0.5)
        rows = events_with(a=(0, 6, "9.9"), b=(0, 4, "00:09.0"))
        code, out, _ = run(files(match=match, events=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "m.json - rate error: period 2: duration_minutes 0.5 is not duration_frames 100 / 600 = 0.167; "
            "duration and time are not checked"])
        self.assertNotIn(MATCH_INFO, lines(out))

    def test_index_mismatch(self) -> None:
        index = copy.deepcopy(INDEX)
        index[1]["away_team"]["id"] = 23
        index[1]["date_time"] = "2025-01-02T00:00:00Z"
        code, out, _ = run(files(index=index))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "i.json - index-mismatch error: away_team.id is 22 in the match file and 23 in the index",
            'i.json - index-mismatch error: date_time is "2025-01-01T00:00:00Z" in the match file '
            'and "2025-01-02T00:00:00Z" in the index'])
        index = copy.deepcopy(INDEX)
        index[1]["home_team"]["id"] = 12
        code, out, _ = run(files(index=index))
        self.assertEqual(problems(out), ["i.json - index-mismatch error: home_team.id is 11 in the match file and 12 in the index"])
        code, out, _ = run(files(index=INDEX[:1]))
        self.assertEqual(problems(out), ["i.json - index-mismatch error: match 1000 is not in the index (1 entries)"])

    def test_index_layout(self) -> None:
        code, out, _ = run(files(index={"id": 1000}))
        self.assertEqual(problems(out), ["i.json - layout error: the file is not a JSON list"])
        index = copy.deepcopy(INDEX)
        del index[1]["home_team"]
        code, out, _ = run(files(index=index))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["i.json - layout error: entry 1: key home_team is missing"])
        self.assertEqual(lines(out)[2:], [EARLIER_INFO, OUTSIDE_INFO, EVENTS_INFO, PHASES_INFO])
        index = copy.deepcopy(INDEX)
        index[0]["id"] = 0
        code, out, _ = run(files(index=index))
        self.assertEqual(problems(out), ["i.json - layout error: entry 0: key id is not a whole number above 0"])


class EventTests(unittest.TestCase):
    def test_events_header(self) -> None:
        data = files()
        data["e.csv"] = event_csv(EVENTS, header=EVENT_HEADER[:7] + ["x"] + EVENT_HEADER[8:])
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["e.csv 1 layout error: line 1 has no column duration"])
        self.assertEqual([x for x in lines(out) if x.startswith("e.csv")], ["e.csv 1 layout error: line 1 has no column duration"])
        data["e.csv"] = event_csv(EVENTS, header=EVENT_HEADER[:-1] + ["team_id"])
        code, out, _ = run(data)
        self.assertEqual(problems(out), ["e.csv 1 layout error: line 1 has column team_id 2 times; expected once"])
        data["e.csv"] = b""
        code, out, _ = run(data)
        self.assertEqual(problems(out), ["e.csv - layout error: the file is empty"])
        data = files()
        data["p.csv"] = b"index,match_id\n0,1000\n"
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        missing = [name for name in (
            "frame_start", "frame_end", "time_start", "time_end", "duration",
            "period", "team_in_possession_id", "attacking_side")]
        self.assertEqual([x for x in lines(out) if x.startswith("p.csv")],
                         ["p.csv 1 layout error: line 1 has no column %s" % name for name in missing])

    def test_header_reports_every_defect_and_skips_rows(self) -> None:
        data = files()
        header = [name for name in EVENT_HEADER if name not in ("time_start", "duration")]
        data["e.csv"] = event_csv(EVENTS, header=header)
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        self.assertEqual([x for x in problems(out) if x.startswith("e.csv")], [
            "e.csv 1 layout error: line 1 has no column time_start",
            "e.csv 1 layout error: line 1 has no column duration"])
        header = list(EVENT_HEADER)
        header[6] = "time_start"
        header[-1] = "duration"
        data["e.csv"] = event_csv(EVENTS, header=header)
        code, out, _ = run(data)
        self.assertEqual([x for x in problems(out) if x.startswith("e.csv")], [
            "e.csv 1 layout error: line 1 has column time_start 2 times; expected once",
            "e.csv 1 layout error: line 1 has no column time_end",
            "e.csv 1 layout error: line 1 has column duration 2 times; expected once"])

    def test_events_cell_layout(self) -> None:
        data = files()
        text = data["e.csv"].decode("utf-8").split("\n")
        text[1] = text[1] + ",extra"
        data["e.csv"] = "\n".join(text).encode("utf-8")
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        self.assertEqual(problems(out)[0], "e.csv 2 layout error: 22 cells; expected 21")
        rows = events_with(a=(1, 4, "1:01.2"), b=(1, 9, "pass"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(problems(out), ['e.csv 3 layout error: column time_start: "1:01.2" is not a time MM:SS.d'])
        rows = events_with(a=(2, 9, "pass"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(problems(out), [
            'e.csv 4 layout error: column event_type: "pass" is not player_possession, off_ball_run, '
            'passing_option or on_ball_engagement'])
        rows = copy.deepcopy(PHASES)
        rows[1][0] = "a"
        code, out, _ = run(files(phases=rows))
        self.assertEqual(problems(out), ['p.csv 3 layout error: column index: "a" is not a whole number of at least 0',
                                         "p.csv 4 phase-index error: index 2; expected 1"])
        self.assertIn("p.csv - phases info: 2 phase rows read; 0 not inside their period", out)

    def test_match_id(self) -> None:
        data = files()
        data["e.csv"] = event_csv(EVENTS, match_id="1001")
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        self.assertEqual(problems(out)[0], "e.csv 2 match-id error: match_id 1001 is not the match file's id 1000")
        self.assertEqual(len(problems(out)), 6)
        data = files()
        data["p.csv"] = phase_csv(PHASES, match_id="1001")
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        self.assertEqual(problems(out)[0], "p.csv 2 match-id error: match_id 1001 is not the match file's id 1000")
        self.assertEqual(len(problems(out)), 3)

    def test_event_id_dup(self) -> None:
        code, out, _ = run(files(events=events_with(a=(2, 0, "2_0"))))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ['e.csv 4 event-id-dup error: event_id "2_0" is also on line 3'])

    def test_frame_order(self) -> None:
        rows = events_with(a=(2, 2, "24"), b=(2, 5, "00:01.4"), c=(2, 6, "0.0"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["e.csv 4 frame-order error: frame_end 24 is below frame_start 25"])
        phases = copy.deepcopy(PHASES)
        phases[2][2], phases[2][4] = "115", "44:59.5"
        code, out, _ = run(files(phases=phases))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["p.csv 4 frame-order error: frame_end 115 is below frame_start 120"])

    def test_out_of_period(self) -> None:
        rows = events_with(a=(2, 2, "115"), b=(2, 5, "00:10.5"), c=(2, 6, "9.0"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["e.csv 4 out-of-period error: frame_end 115 is outside period 1 (frames 10 to 110)"])
        rows = events_with(a=(2, 2, "110"), b=(2, 5, "00:10.0"), c=(2, 6, "8.5"))
        self.assertEqual(run(files(events=rows))[0], 0)
        rows = events_with(a=(3, 3, "5"), b=(3, 6, "2.5"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(problems(out), ["e.csv 5 out-of-period error: frame_physical_start 5 is outside period 1 (frames 10 to 110)"])
        match = copy.deepcopy(MATCH)
        match["match_periods"] = match["match_periods"][:1]
        match["home_team_side"] = ["left_to_right"]
        code, out, _ = run(files(match=match))
        self.assertEqual(problems(out), [
            "e.csv 6 out-of-period error: period 2 is not in the match file",
            "e.csv 7 out-of-period error: period 2 is not in the match file",
            "p.csv 4 out-of-period error: period 2 is not in the match file"])

    def test_team_and_side(self) -> None:
        rows = events_with(a=(1, 11, "33"), b=(3, 8, "left_to_right"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "e.csv 3 team error: team_id 33 is neither the home team 11 nor the away team 22",
            "e.csv 5 side error: attacking_side left_to_right but home_team_side gives right_to_left "
            "for team 22 in period 1"])

    def test_equal_team_ids_keep_the_home_side(self) -> None:
        match = copy.deepcopy(MATCH)
        match["away_team"]["id"] = 11
        index = copy.deepcopy(INDEX)
        index[1]["away_team"]["id"] = 11
        rows = events_with(a=(3, 11, "11"), b=(3, 8, "left_to_right"),
                           c=(4, 11, "11"), d=(4, 8, "right_to_left"))
        phases = copy.deepcopy(PHASES)
        phases[1][7] = "11"
        phases[1][8] = "left_to_right"
        code, out, _ = run(files(match=match, events=rows, phases=phases, index=index))
        self.assertEqual(code, 0)
        self.assertEqual(problems(out), [])

    def test_player_not_in_match(self) -> None:
        rows = events_with(a=(1, 10, "999"), b=(4, 10, "999"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(code, 0)
        self.assertEqual(problems(out), [
            "e.csv 3 player-not-in-match warning: player_id 999 is not in the match file's players list "
            "(2 rows, the first on this line)"])

    def test_duration_possession(self) -> None:
        code, out, _ = run(files(events=events_with(a=(0, 6, "9.9"))))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["e.csv 2 duration error: duration 9.9 is not (frame_end 30 - frame_start 20) / 10 = 1.0"])

    def test_duration_engagement_from_frame_start(self) -> None:
        code, out, _ = run(files(events=events_with(a=(3, 6, "0.4"))))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "e.csv 5 duration error: duration 0.4 is not (frame_end 30 - frame_physical_start 24) / 10 = 0.6"])

    def test_time(self) -> None:
        rows = events_with(a=(3, 4, "00:01.6"), b=(4, 5, "45:12.0"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "e.csv 5 time error: time_start 00:01.6 is not 00:00.0 + (frame_physical_start 24 - period 1 "
            "start_frame 10) / 10 = 00:01.4",
            "e.csv 6 time error: time_end 45:12.0 is not 45:00.0 + (frame_end 140 - period 2 "
            "start_frame 120) / 10 = 45:02.0"])

    def test_physical_start(self) -> None:
        cases = [
            (events_with(a=(3, 3, "")), "e.csv 5 physical-start error: frame_physical_start is blank on an on_ball_engagement row"),
            (events_with(a=(3, 3, "27")), "e.csv 5 physical-start error: frame_physical_start 27 is above frame_start 26"),
            (events_with(a=(0, 3, "20")), "e.csv 2 physical-start error: frame_physical_start 20 is filled on a "
                                          "player_possession row; only on_ball_engagement rows have it"),
        ]
        for rows, message in cases:
            with self.subTest(message=message):
                code, out, _ = run(files(events=rows))
                self.assertEqual(code, 1)
                self.assertEqual(problems(out), [message])

    def test_filled_physical_on_other_row_still_checks_times(self) -> None:
        rows = events_with(a=(0, 3, "20"), b=(0, 4, "00:01.1"), c=(0, 6, "9.9"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "e.csv 2 physical-start error: frame_physical_start 20 is filled on a "
            "player_possession row; only on_ball_engagement rows have it",
            "e.csv 2 duration error: duration 9.9 is not (frame_end 30 - frame_start 20) / 10 = 1.0",
            "e.csv 2 time error: time_start 00:01.1 is not 00:00.0 + (frame_start 20 - period 1 "
            "start_frame 10) / 10 = 00:01.0"])

    def test_position_pair(self) -> None:
        code, out, _ = run(files(events=events_with(a=(1, 15, ""))))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ['e.csv 3 position error: x_end is "8.0" but y_end is blank'])
        self.assertIn("e.csv - outside info: 2 of 11 start and end positions", out)
        code, out, _ = run(files(events=events_with(a=(4, 12, "5.0"), b=(4, 15, "-5.0"))))
        self.assertEqual(code, 0)
        self.assertIn("e.csv - outside info: 0 of 12 start and end positions lie beyond half the pitch length 52.5 "
                      "or half the width 34; largest overshoot x none, y none", out)

    def test_assoc_missing(self) -> None:
        rows = events_with(a=(1, 16, "9_9"), b=(2, 16, "2_0"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            'e.csv 3 assoc-missing error: associated_player_possession_event_id "9_9" names no row, '
            "not a player_possession row",
            'e.csv 4 assoc-missing error: associated_player_possession_event_id "2_0" names a off_ball_run row, '
            "not a player_possession row"])

    def test_assoc_frames(self) -> None:
        rows = events_with(a=(1, 17, "21"), b=(3, 18, "31"), c=(2, 18, "30"), d=(0, 17, "20"))
        code, out, _ = run(files(events=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "e.csv 2 assoc-frames error: an associated possession frame is filled but "
            "associated_player_possession_event_id is blank",
            'e.csv 3 assoc-frames error: associated_player_possession_frame_start 21 is not frame_start 20 of "1_0" on line 2',
            "e.csv 4 assoc-frames error: associated_player_possession_frame_end 30 is filled on a passing_option row; "
            "only on_ball_engagement rows have it",
            'e.csv 5 assoc-frames error: associated_player_possession_frame_end 31 is not frame_end 30 of "1_0" on line 2'])

    def test_no_data_rows(self) -> None:
        code, out, _ = run(files(events=[], phases=[]))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["e.csv - layout error: the file has no data rows",
                                         "p.csv - layout error: the file has no data rows"])


class PhaseTests(unittest.TestCase):
    def test_phase_out_of_period(self) -> None:
        rows = copy.deepcopy(PHASES)
        rows[1][2], rows[1][4], rows[1][5] = "115", "00:10.5", "5.5"
        code, out, _ = run(files(phases=rows))
        self.assertEqual(code, 0)
        self.assertEqual(problems(out), [
            "p.csv 3 phase-out-of-period warning: frames 60 to 115 are not inside period 1 (frames 10 to 110)"])
        self.assertIn("p.csv - phases info: 3 phase rows read; 1 not inside their period", out)
        rows = copy.deepcopy(PHASES)
        rows[0][1], rows[0][5] = "5", "5.5"
        code, out, _ = run(files(phases=rows))
        self.assertEqual(code, 0)
        self.assertEqual(problems(out), [
            "p.csv 2 phase-out-of-period warning: frames 5 to 60 are not inside period 1 (frames 10 to 110)"])

    def test_phase_overlap(self) -> None:
        rows = copy.deepcopy(PHASES)
        rows[1][1], rows[1][3], rows[1][5] = "55", "00:04.5", "5.5"
        code, out, _ = run(files(phases=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["p.csv 3 phase-overlap error: frame_start 55 is before frame_end 60 of the phase on line 2"])

    def test_phase_index(self) -> None:
        rows = copy.deepcopy(PHASES)
        rows[2][0] = "3"
        code, out, _ = run(files(phases=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), ["p.csv 4 phase-index error: index 3; expected 2"])

    def test_phase_side_and_time(self) -> None:
        rows = copy.deepcopy(PHASES)
        rows[2][8] = "left_to_right"
        rows[0][5] = "5.1"
        rows[1][7] = "33"
        rows[2][3] = "45:00.1"
        code, out, _ = run(files(phases=rows))
        self.assertEqual(code, 1)
        self.assertEqual(problems(out), [
            "p.csv 2 duration error: duration 5.1 is not (frame_end 60 - frame_start 10) / 10 = 5.0",
            "p.csv 3 team error: team_in_possession_id 33 is neither the home team 11 nor the away team 22",
            "p.csv 4 time error: time_start 45:00.1 is not 45:00.0 + (frame_start 120 - period 2 start_frame 120) / 10 = 45:00.0",
            "p.csv 4 side error: attacking_side left_to_right but home_team_side gives right_to_left for team 11 in period 2"])


class CliTests(unittest.TestCase):
    def test_usage_errors(self) -> None:
        cases = [
            ([], "--match is required"),
            (["--match", "m.json"], "--events is required"),
            (["--json", "--json"], "--json given twice"),
            (["--match", "a", "--match", "b"], "--match given twice"),
            (["--events"], "--events needs a file name"),
            (["--match", "m.json", "--events", "e.csv", "extra"], "unexpected argument extra"),
        ]
        for argv, message in cases:
            with self.subTest(message=message):
                code, out, err = run(files(), argv)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertEqual(err, "error: %s\n%s\n" % (message, USAGE))

    def test_input_errors(self) -> None:
        base = ["--match", "m.json", "--events", "e.csv"]
        cases = [
            (dict(files(), **{"m.json": b"{"}), base, "m.json: input error: the file is not valid JSON\n"),
            (dict(files(), **{"m.json": b'{"id": NaN}'}), base, "m.json: input error: the file is not valid JSON\n"),
            (dict(files(), **{"m.json": b'{"pitch_width": 1e999}'}), base, "m.json: input error: the file is not valid JSON\n"),
            (dict(files(), **{"m.json": b"[" * 100000}), base, "m.json: input error: the file is not valid JSON\n"),
            (dict(files(), **{"m.json": b"\xff"}), base, "m.json: input error: the file is not UTF-8\n"),
            (dict(files(), **{"e.csv": files()["e.csv"] + b"\xc3\n"}), base, "e.csv: input error: line 8 is not UTF-8\n"),
            (files(), ["--match", "m.json", "--events", "missing.csv"], "missing.csv: input error: cannot read the file\n"),
        ]
        for data, argv, message in cases:
            with self.subTest(message=message):
                code, out, err = run(data, argv)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertEqual(err, message)

    def test_json_output(self) -> None:
        code, out, _ = run(files(events=events_with(a=(0, 6, "9.9"))),
                           ["--json", "--match", "m.json", "--events", "e.csv"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(list(data), ["files", "findings", "not_shown", "errors", "warnings", "infos", "not_checked"])
        self.assertEqual(data["files"], {"match": "m.json", "events": "e.csv", "phases": None, "index": None})
        self.assertEqual(data["findings"][1], {"file": "e.csv", "line": "2", "check": "duration", "severity": "error",
                                               "message": "duration 9.9 is not (frame_end 30 - frame_start 20) / 10 = 1.0"})
        self.assertEqual((data["errors"], data["warnings"], data["infos"]), (1, 0, 4))
        self.assertEqual(data["not_checked"], FOOTER)

    def test_not_shown_cap(self) -> None:
        rows = [copy.deepcopy(EVENTS[0]) for _ in range(MAX_SHOWN + 3)]
        code, out, _ = run(files(events=rows), ["--match", "m.json", "--events", "e.csv"])
        self.assertEqual(code, 1)
        shown = [x for x in lines(out) if " event-id-dup " in x]
        self.assertEqual(len(shown), MAX_SHOWN + 1)
        self.assertEqual(shown[-1], "e.csv - event-id-dup error: 2 more not shown")
        self.assertIn("result errors=12 warnings=0 infos=4", out)

    def test_crlf_lines(self) -> None:
        plain = files()
        plain["e.csv"] = plain["e.csv"].replace(b",event_subtype\n", b"\n").replace(b",x\n", b"\n")
        plain["p.csv"] = plain["p.csv"].replace(b",phase_type\n", b"\n").replace(b",build_up\n", b"\n")
        crlf = dict(plain)
        crlf["e.csv"] = plain["e.csv"].replace(b"\n", b"\r\n")
        crlf["p.csv"] = plain["p.csv"].replace(b"\n", b"\r\n")
        self.assertEqual(run(crlf), run(files()))


if __name__ == "__main__":
    unittest.main()
