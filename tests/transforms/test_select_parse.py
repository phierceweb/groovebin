"""Reading a transform off a command line: conditions into Ranges, operations into Operations, and
the values each refuses."""

import pytest

from groovebin.transforms import Operation, Range, parse_operation, parse_select, ticks_of
from groovebin.transforms.select_parse import number, whole_number


def test_parse_select_reads_every_comparator_and_the_units():
    got = parse_select("pitch=36-47,velocity<40,position>=9,length=1/16-1/8,channel!=10", ppq=960)
    assert got == {"pitch": Range(36, 47), "velocity": Range(None, 40, hi_open=True), "tick": Range(9, None),
                   "length": Range(240, 480), "channel": Range(10, 10, outside=True)}
    assert parse_select("velocity<=40", ppq=960) == {"velocity": Range(None, 40)}
    assert parse_select("velocity>40", ppq=960) == {"velocity": Range(40, None, lo_open=True)}
    assert parse_select("velocity=64", ppq=960) == {"velocity": Range(64, 64)}
    assert parse_select("length=120t", ppq=960) == {"length": Range(120, 120)}


@pytest.mark.parametrize(("text", "message"), [
    ("pitch", "bad condition 'pitch'"), ("size=3", "no note field 'size'"), ("pitch=47-36", "runs backwards"),
    ("pitch=x", "'x' is not a number"), ("pitch=1,pitch=2", "pitch is given twice"), ("length=1/12", "not a grid"),
])
def test_bad_conditions_are_named(text, message):
    with pytest.raises(ValueError, match=message):
        parse_select(text, ppq=960)


def test_ticks_of_reads_ticks_and_note_values():
    assert (ticks_of("240", 960), ticks_of("240t", 960), ticks_of("1/16", 960), ticks_of("-10", 960)) == (240, 240, 240, -10)
    with pytest.raises(ValueError, match="not a tick count or a note value"):
        ticks_of("fast", 960)


def test_parse_operation_reads_each_shape():
    assert parse_operation("set", "velocity=64", ppq=960) == Operation("velocity", "set", 64)
    assert parse_operation("add", "velocity=-10", ppq=960) == Operation("velocity", "add", -10)
    assert parse_operation("mul", "length=0.5", ppq=960) == Operation("length", "mul", 0.5)
    assert parse_operation("random", "position=30t", ppq=960) == Operation("tick", "random", 30)
    assert parse_operation("quantize", "position=1/16", ppq=960) == Operation("tick", "quantize", 240)
    assert parse_operation("crescendo", "velocity=40..120", ppq=960) == Operation("velocity", "crescendo", (40, 120))
    assert parse_operation("reverse", "pitch", ppq=960) == Operation("pitch", "reverse")
    assert parse_operation("flip", "pitch=60", ppq=960) == Operation("pitch", "flip", 60)


@pytest.mark.parametrize(("op", "spec", "message"), [
    ("grow", "velocity=1", "no operation 'grow'"), ("set", "size=1", "no note field"), ("reverse", "pitch=60", "no value"),
    ("set", "velocity", "takes FIELD=VALUE"), ("crescendo", "velocity=40", "LO..HI"), ("random", "velocity=-1", "0 or more"),
    ("quantize", "position=0", "1 tick or more"), ("mul", "velocity=inf", "not a number"),
])
def test_bad_operations_are_named(op, spec, message):
    with pytest.raises(ValueError, match=message):
        parse_operation(op, spec, ppq=960)


@pytest.mark.parametrize(("op", "spec"), [("add", "position=" + "9" * 310), ("set", "length=" + "9" * 310),
                                          ("crescendo", "length=1.." + "9" * 310)])
def test_a_tick_past_what_a_file_can_hold_is_refused_where_it_is_read(op, spec):
    with pytest.raises(ValueError, match="is past"):
        parse_operation(op, spec, ppq=960)


def test_the_tick_limit_is_put_only_on_a_value_a_file_has_to_hold():
    """A `--select` bound is compared, never written; a 7-bit field holds to its own range instead;
    a grid denominator is not a tick count."""
    assert parse_select("length>" + "9" * 310, ppq=960)["length"].lo == int("9" * 310)
    assert parse_operation("set", "velocity=" + "9" * 310, ppq=960).value == int("9" * 310)
    with pytest.raises(ValueError, match="is not a grid of 1/1 to 1/64"):
        parse_operation("add", "position=1/300000000", ppq=960)


def test_ticks_of_reads_triplet_note_values():
    assert (ticks_of("1/8t", 960), ticks_of("1/16t", 960)) == (320, 160)
    assert parse_operation("quantize", "position=1/8t", ppq=960).value == 320
    assert parse_select("length=1/16t-1/8t", ppq=960)["length"].hi == 320


def test_a_position_written_as_a_time_comes_back_in_milliseconds():
    assert parse_select("position=0:30-1:05.5", ppq=960, times=True) == {"time": Range(30_000, 65_500)}
    assert parse_select("position>=12.5s,pitch=36", ppq=960, times=True) == {"time": Range(12_500, None),
                                                                             "pitch": Range(36, 36)}
    assert parse_select("position!=90s", ppq=960, times=True) == {"time": Range(90_000, 90_000, outside=True)}
    assert parse_select("position=0:00.167", ppq=960, times=True) == {"time": Range(167, 167)}
    assert parse_select("position=0:01.5000", ppq=960, times=True) == {"time": Range(1500, 1500)}
    assert parse_select("position=9-12", ppq=960, times=True) == {"tick": Range(9, 12)}


NINES = "9" * 5000


@pytest.mark.parametrize(("text", "message"), [
    ("position=9-1:30", "a position range is bars or times at both ends, not '9-1:30'"),
    ("position=1:05-0:30", "runs backwards"), ("position=9,position=0:30", "position is given twice"),
    ("position=1:5", "'1:5' is not a bar like 9.5 or a time like 1:05.5 or 65.5s"),
    ("position=1:60", "is not a bar"), ("position=-5s", "is not a bar"), ("length=30s", "not a tick count"),
    ("position=0:00.1666", "'0:00.1666' is finer than a millisecond, the most a time is read to"),
    ("position=0:01.50001", "'0:01.50001' is finer than a millisecond"),
    ("position=1:05.5-", r"a range of '1:05.5-' needs both ends"), ("pitch=36-", "a range of '36-' needs both ends"),
    ("pitch=-5-10", "a range of '-5-10' starts below 0"), ("position=-0:01-0:02", "a range of '-0:01-0:02' starts below 0"),
    ("position=٦٥.٥s", "is not a bar like 9.5 or a time"), ("position=1:0٥", "is not a bar like 9.5 or a time"),
    pytest.param(f"position={NINES}:00", "is not a bar like 9.5 or a time", id="huge-minutes"),
    pytest.param(f"position={NINES[:400]}s", "is not a bar like 9.5 or a time", id="huge-seconds"),
])
def test_a_position_in_time_that_cannot_be_read_is_named(text, message):
    with pytest.raises(ValueError, match=message):
        parse_select(text, ppq=960, times=True)


@pytest.mark.parametrize(("text", "message"), [
    ("position=0:30-1:00", "'0:30' is a time: give the position in bars"),
    ("position=9-1:30", "'1:30' is a time: give the position in bars"),
    ("position=abc", "'abc' is not a bar like 9.5$"),
])
def test_a_caller_that_converts_no_times_is_never_offered_one(text, message):
    with pytest.raises(ValueError, match=message):
        parse_select(text, ppq=960)


def test_a_crescendo_takes_dotted_values_at_both_ends():
    assert parse_operation("crescendo", "length=1/8...1/4.", ppq=960) == Operation("length", "crescendo", (720, 1440))
    assert parse_operation("crescendo", "position=1/8..1/4.", ppq=960).value == (480, 1440)


def test_ticks_of_names_every_kind_of_note_value():
    with pytest.raises(ValueError, match=r"'abc' is not a tick count or a note value like 1/16, 1/8t or 1/8\.$"):
        ticks_of("abc", 960)


def test_ticks_of_reads_dotted_note_values():
    assert (ticks_of("1/8.", 960), ticks_of(" 1/16. ", 960)) == (720, 360)
    assert parse_operation("quantize", "position=1/8.", ppq=960).value == 720
    assert parse_operation("set", "length=1/4.", ppq=960).value == 1440
    assert (parse_select("length=1/16.-1/8.", ppq=960)["length"].lo, parse_select("length>=1/8.", ppq=960)["length"].lo) \
        == (360, 720)
    with pytest.raises(ValueError, match="not a whole number of ticks"):
        ticks_of("1/64.", 112)


@pytest.mark.parametrize("text", ["٣", "1.٥", "²", "1_0"])
def test_a_number_takes_ascii_digits_only(text):
    with pytest.raises(ValueError, match="is not a number"):
        parse_select(f"velocity={text}", ppq=960)


@pytest.mark.parametrize("text", ["٣", "²", "1_0", "1.0"])
def test_a_whole_number_takes_ascii_digits_only(text):
    with pytest.raises(ValueError, match="is not a whole number"):
        parse_operation("add", f"velocity={text}", ppq=960)
    assert parse_operation("add", "velocity=+2", ppq=960).value == 2


@pytest.mark.parametrize("space", ["\x1c", "\x1d", "\x1e", "\x1f", "\x85", "\xa0"])
def test_a_number_and_a_whole_number_take_any_space_str_strip_takes_off(space):
    """Python's ``int`` and ``float`` refuse U+001C to U+001F around digits, which ``str.strip`` takes off."""
    assert (whole_number(f"{space}2{space}"), number(f"1.5{space}"), number(f"{space}7")) == (2, 1.5, 7.0)


@pytest.mark.parametrize("text", ["٢٤٠", "٢٤٠t", "²", "2_40"])
def test_a_tick_count_takes_ascii_digits_only(text):
    with pytest.raises(ValueError, match="not a tick count or a note value"):
        ticks_of(text, 960)
