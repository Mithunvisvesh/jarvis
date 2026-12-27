"""When reminders are due, on a fixed clock. Friday 25 December 2026, 10:00."""
from datetime import datetime, timedelta

import pytest

from app.demo_data import load_demo_data
from app.reminder_parser import deterministic_parse, parse_when
from app.reminder_store import (
    InvalidReminder,
    add_reminder,
    dismiss_reminder,
    get_due_reminders,
    list_reminders,
    load_reminders,
    save_reminders,
    snooze_reminder,
    update_reminder,
)
from app.reminder_time import parse_clock
from app.welcome_helper import build_reminder_context

NOW = datetime(2026, 12, 25, 10, 0)


def at(day, hour, minute=0, month=12, year=2026):
    return datetime(year, month, day, hour, minute)


def state(now):
    return list_reminders(now)[0]["state"]


def old(**fields):
    """A reminder as earlier versions saved it."""
    save_reminders([{"id": "old", "title": "old one", "type": "one-time", "day": None,
                     "created_at": NOW.isoformat(), **fields}])


@pytest.mark.parametrize("text, expected", [
    ("2 PM", "14:00"), ("02:00 PM", "14:00"), ("14:00", "14:00"), ("12 am", "00:00"), ("12:30 pm", "12:30"),
    ("9:05", "09:05"), ("5 p.m.", "17:00"), ("noon", "12:00"),
    ("banana", None), ("", None), (None, None), ("25:00", None), ("10:75", None), ("13 pm", None), ("0 am", None), ("7", None),
])
def test_clock(text, expected):
    assert parse_clock(text) == expected


def test_afternoon_time_from_the_agenda_form_is_due():
    add_reminder("call", "one-time", "02:00 PM", now=NOW)
    assert get_due_reminders(at(25, 13, 59)) == []
    assert len(get_due_reminders(at(25, 14))) == 1


@pytest.mark.parametrize("late", [timedelta(minutes=1), timedelta(hours=5), timedelta(days=3)])
def test_a_missed_reminder_is_still_due(late):
    add_reminder("call", "one-time", "14:00", now=NOW)
    assert len(get_due_reminders(at(25, 14) + late)) == 1
    assert state(at(25, 14) + late) == "overdue"


def test_tomorrow_is_the_day_after_it_was_said_and_becomes_overdue():
    add_reminder("call", "one-time", "09:00", "tomorrow", now=NOW)
    assert state(at(25, 23)) == "upcoming"
    assert state(at(26, 8)) == "today"
    assert state(at(27, 8)) == "overdue"
    assert build_reminder_context(load_reminders(), at(27, 8))[0] == 1


@pytest.mark.parametrize("fields, due_at", [
    ({"time": "02:00 PM"}, at(25, 14)),
    ({"time": "14:00", "day": "tomorrow"}, at(26, 14)),
    ({"time": "14:00", "day": "January 2"}, at(2, 14, month=1, year=2027)),
    ({"time": "02:00 PM", "completed": False}, at(25, 14)),
])
def test_old_formats_work_and_are_not_rewritten(fields, due_at):
    old(**fields)
    before = load_reminders()
    assert get_due_reminders(due_at - timedelta(minutes=1)) == []
    assert len(get_due_reminders(due_at)) == 1
    assert load_reminders() == before


@pytest.mark.parametrize("fields", [{"time": "banana"}, {"time": None}, {"time": "10:00", "day": "someday"}, {}])
def test_an_old_reminder_that_makes_no_sense_is_shown_but_never_breaks(fields):
    old(**fields)
    assert get_due_reminders(at(31, 23)) == []
    assert state(at(31, 23)) == "upcoming"


@pytest.mark.parametrize("args", [
    ("call", "one-time", "banana"), ("call", "one-time", "25:00"), ("call", "yearly", "10:00"),
    ("call", "weekly", "10:00"), ("call", "one-time", "10:00", "February 30"), ("  ", "daily", "10:00"),
    ("call", "one-time", "09:00", "today"), ("call", "one-time", "09:00", "2020-01-01"),
])
def test_impossible_reminders_are_refused(args):
    with pytest.raises(InvalidReminder):
        add_reminder(*args, now=NOW)
    assert load_reminders() == []


def test_a_time_that_has_passed_means_tomorrow():
    assert add_reminder("call", "one-time", "09:00", now=NOW)["date"] == "2026-12-26"
    assert add_reminder("call", "one-time", "10:00", now=NOW + timedelta(seconds=30))["date"] == "2026-12-25"


def test_daily_is_due_every_day_until_ticked_off():
    rem = add_reminder("medicine", "daily", "08:00", now=NOW)
    assert get_due_reminders(at(25, 23)) == []  # 08:00 had passed when it was made
    assert len(get_due_reminders(at(26, 8))) == 1
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 9))
    assert get_due_reminders(at(26, 20)) == [] and state(at(26, 20)) == "done"
    assert len(get_due_reminders(at(27, 8))) == 1
    update_reminder(rem["id"], {"status": "completed"}, now=at(27, 9))
    update_reminder(rem["id"], {"status": "completed"}, now=at(28, 7))  # early, before its time
    assert get_due_reminders(at(28, 9)) == [] and state(at(28, 7, 30)) == "done"
    assert state(at(29, 7)) == "today"


def test_weekly_is_due_on_its_day_only():
    rem = add_reminder("call", "weekly", "09:00", "sunday", now=NOW)
    assert get_due_reminders(at(26, 12)) == []
    assert len(get_due_reminders(at(27, 9))) == 1
    update_reminder(rem["id"], {"status": "completed"}, now=at(27, 9, 5))
    assert get_due_reminders(at(28, 9)) == []
    assert len(get_due_reminders(at(3, 9, month=1, year=2027))) == 1


def test_ticking_after_midnight_counts_for_yesterday_only():
    rem = add_reminder("medicine", "daily", "23:00", now=at(24, 9))
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 0, 30))
    assert get_due_reminders(at(26, 1)) == [] and state(at(26, 1)) == "today"
    assert len(get_due_reminders(at(26, 23, 1))) == 1


def test_ticking_a_reminder_snoozed_past_midnight_keeps_the_next_one():
    rem = add_reminder("medicine", "daily", "23:55", now=at(25, 9))
    snooze_reminder(rem["id"], 10, now=at(25, 23, 56))
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 0, 7))
    assert get_due_reminders(at(26, 0, 8)) == []
    assert len(get_due_reminders(at(26, 23, 55))) == 1


@pytest.mark.parametrize("rtype, day", [("daily", None), ("weekly", "Saturday")])
def test_ticking_twice_does_not_touch_the_next_turn(rtype, day):
    rem = add_reminder("medicine", rtype, "08:00", day, now=NOW)
    for minute in (5, 5, 6):
        update_reminder(rem["id"], {"status": "completed"}, now=at(26, 8, minute))
    after = at(26, 8) + timedelta(days=1 if rtype == "daily" else 7)
    assert len(get_due_reminders(after)) == 1


def test_ticking_during_a_snooze():
    rem = add_reminder("medicine", "daily", "19:00", now=NOW)
    snooze_reminder(rem["id"], 10, now=NOW)  # before its first turn
    update_reminder(rem["id"], {"status": "completed"}, now=NOW)
    assert state(NOW) == "done" and get_due_reminders(at(25, 20)) == []
    snooze_reminder(rem["id"], 10, now=at(26, 19, 1))
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 19, 5))
    assert state(at(26, 19, 20)) == "done" and get_due_reminders(at(26, 19, 20)) == []
    assert len(get_due_reminders(at(27, 19))) == 1


@pytest.mark.parametrize("rtype, day, due", [("daily", None, at(26, 9)), ("weekly", "Friday", at(1, 9, month=1, year=2027))])
def test_ticking_before_the_first_turn_skips_that_turn_only(rtype, day, due):
    rem = add_reminder("call", rtype, "09:00", day, now=NOW)
    update_reminder(rem["id"], {"status": "completed"}, now=NOW)
    assert state(NOW) == "done"
    assert get_due_reminders(due) == []
    after = due + timedelta(days=1 if rtype == "daily" else 7)
    assert len(get_due_reminders(after)) == 1
    update_reminder(rem["id"], {"status": "pending"}, now=NOW)
    assert state(NOW) == "upcoming"


@pytest.mark.parametrize("rtype", ["one-time", "daily"])
def test_snooze_and_dismiss(rtype):
    rem = add_reminder("call", rtype, "14:00", now=NOW)
    snooze_reminder(rem["id"], 10, now=at(25, 14, 1))
    assert get_due_reminders(at(25, 14, 10)) == []
    assert len(get_due_reminders(at(25, 14, 11))) == 1
    dismiss_reminder(rem["id"], now=at(25, 14, 12))
    assert get_due_reminders(at(25, 20)) == []
    assert len(get_due_reminders(at(26, 14))) == (1 if rtype == "daily" else 0)


def test_moving_a_finished_reminder_opens_it_again():
    rem = add_reminder("call", "one-time", "14:00", "tomorrow", now=NOW)
    update_reminder(rem["id"], {"status": "completed"}, now=NOW)
    moved = update_reminder(rem["id"], {"time": "7 PM"}, now=NOW)
    assert (moved["date"], moved["time"], moved["status"]) == ("2026-12-26", "19:00", "pending")


def test_the_same_source_is_saved_once():
    first = add_reminder("call", "daily", "14:00", source_id="m1")
    assert add_reminder("call", "daily", "14:00", source_id="m1")["id"] == first["id"]
    assert len(load_reminders()) == 1


def test_demo_reminders_can_become_due():
    load_demo_data()
    assert len(get_due_reminders(datetime.now() + timedelta(days=2))) == 3


@pytest.mark.parametrize("prompt, title, rtype, time, day", [
    ("remind me in 10 minutes to stretch", "stretch", "one-time", "10:10", "2026-12-25"),
    ("remind me to call home in half an hour", "call home", "one-time", "10:30", "2026-12-25"),
    ("remind me to call Asha on Friday at 5", "call Asha", "one-time", "17:00", "Friday"),
    ("remind me to pay rent on 1st January at 10am", "pay rent", "one-time", "10:00", "January 1"),
    ("I have a meeting with Ravi tomorrow at 11:30", "meeting with Ravi", "one-time", "11:30", "tomorrow"),
    ("set a reminder for gym every morning", "gym", "daily", "08:00", None),
    ("remind me the day after tomorrow at noon to rest", "rest", "one-time", "12:00", "2026-12-27"),
    ("remind me to finish the report today", "finish the report", "one-time", "11:00", "today"),
    ("Check the system and remind me at 4 PM to check again", "check again", "one-time", "16:00", None),
])
def test_everyday_phrases(prompt, title, rtype, time, day):
    assert deterministic_parse(prompt, NOW) == {"title": title, "type": rtype, "time": time, "day": day}


@pytest.mark.parametrize("text, expected", [
    ("2:00 PM", ("one-time", "14:00", None)),
    ("tomorrow at 5 PM", ("one-time", "17:00", "tomorrow")),
    ("every Sunday at 9 AM", ("weekly", "09:00", "Sunday")),
    ("banana", None), ("25:99", None), ("5 PM banana", None), ("", None),
])
def test_the_when_box(text, expected):
    parsed = parse_when(text, NOW)
    assert (parsed and (parsed["type"], parsed["time"], parsed["day"])) == expected


def test_ticking_again_after_a_snooze_keeps_tomorrow():
    rem = add_reminder("medicine", "daily", "08:00", now=NOW)
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 8, 1))
    snooze_reminder(rem["id"], 10, now=at(26, 8, 2))
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 8, 13))
    assert get_due_reminders(at(26, 9)) == [] and len(get_due_reminders(at(27, 8))) == 1


def test_ticking_after_an_early_snooze_covers_todays_turn():
    rem = add_reminder("medicine", "daily", "21:00", now=at(25, 20))
    update_reminder(rem["id"], {"status": "completed"}, now=at(25, 21, 5))
    snooze_reminder(rem["id"], 10, now=at(26, 20))
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 20, 5))
    assert get_due_reminders(at(26, 21, 1)) == [] and len(get_due_reminders(at(27, 21))) == 1


def test_ticked_early_then_snoozed_then_ticked_again():
    rem = add_reminder("medicine", "daily", "09:00", now=at(25, 8))
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 8))
    snooze_reminder(rem["id"], 10, now=at(26, 8, 1))
    assert len(get_due_reminders(at(26, 8, 12))) == 1
    update_reminder(rem["id"], {"status": "completed"}, now=at(26, 8, 15))
    assert get_due_reminders(at(26, 9, 1)) == [] and len(get_due_reminders(at(27, 9))) == 1


@pytest.mark.parametrize("text, title", [
    ("I need a reminder for the dentist tomorrow at 4 pm", "the dentist"),
    ("I'd like a reminder to call home at 5 pm", "call home"),
    ("Set up a reminder for the team meeting at 4 pm", "the team meeting"),
])
def test_request_words_stay_out_of_the_title(text, title):
    assert deterministic_parse(text, NOW)["title"] == title
