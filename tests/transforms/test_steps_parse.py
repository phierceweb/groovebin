"""transforms.steps_parse: --op and --preset text into steps, and the orders of steps that cannot work. Each refusal is
a plain ValueError in the words `groovebin transform` prints."""

import pytest
from doc_sentences import holds

from groovebin.harmony import Scale
from groovebin.transforms import (BY_NAME, OpsStep, PresetStep, parse_steps, parse_value, reads_key,
                                  refuse_follow_order, refuse_moved_keys)

PPQ = 480
TWO_KEYS = [(0, Scale(9, "minor")), (1920, Scale(0, "major"))]


def steps(*given: tuple[str, str]):
    return parse_steps(list(given), ppq=PPQ)


def refusal(call) -> str:
    with pytest.raises(ValueError) as caught:
        call()
    assert type(caught.value) is ValueError
    return str(caught.value)


def test_consecutive_ops_are_one_step_and_a_preset_between_splits_them():
    got = steps(("op", "add:velocity=10"), ("op", "mul:velocity=2"), ("preset", "reverse-pitch"),
                ("op", "set:channel=2"))
    assert [type(s) for s in got] == [OpsStep, PresetStep, OpsStep]
    assert [(o.op, o.field) for o in got[0].operations] == [("add", "velocity"), ("mul", "velocity")]
    assert got[1] == PresetStep("reverse-pitch", None, "reverse-pitch")
    assert [(o.op, o.field) for o in got[2].operations] == [("set", "channel")]


def test_an_op_with_no_colon_is_refused():
    assert refusal(lambda: steps(("op", "add"))) == "--op 'add': OP:FIELD[=VALUE]"


def test_an_unknown_preset_is_refused_by_its_name():
    assert refusal(lambda: steps(("preset", " nope =1"))) == "--preset 'nope': no such preset; --presets lists them"


def test_a_follow_chart_that_does_not_read_is_refused_with_the_text_given():
    with pytest.raises(ValueError) as inner:
        parse_value(BY_NAME["follow"], "| x |", ppq=PPQ)
    assert refusal(lambda: steps(("preset", "follow=| x |"))) == f"'follow=| x |': {inner.value}"


def test_another_presets_value_is_refused_in_its_own_words():
    with pytest.raises(ValueError) as inner:
        parse_value(BY_NAME["humanize"], "abc", ppq=PPQ)
    with pytest.raises(ValueError) as caught:
        steps(("preset", "humanize=abc"))
    assert str(caught.value) == str(inner.value)


@pytest.mark.parametrize("first, moved", [(("op", "add:position=1/16"), "add:position"),
                                          (("op", "add:pitch=2"), "add:pitch"),
                                          (("preset", "reverse-position"), "reverse-position"),
                                          (("preset", "humanize=pos=5,vel=10,len=0"), "humanize")])
def test_follow_after_a_step_that_moved_the_notes_is_refused(first, moved):
    assert refusal(lambda: refuse_follow_order(steps(first, ("preset", "follow=| Am |")), key_given=False)) == (
        f"follow reads the chords the notes were played over, and {moved} has moved them: put follow first, or run it "
        "on the copy")


@pytest.mark.parametrize("before, moved", [
    ([("op", "add:position=1/16"), ("preset", "legato"), ("op", "add:pitch=2")], "add:position"),
    ([("op", "add:pitch=2"), ("preset", "legato"), ("op", "add:velocity=10")], "add:pitch"),
    ([("op", "add:velocity=10"), ("op", "add:pitch=2"), ("op", "add:position=1/16")], "add:pitch"),
    ([("preset", "reverse-position"), ("preset", "half-speed")], "reverse-position"),
    ([("op", "add:pitch=2"), ("preset", "reverse-position")], "add:pitch"),
    ([("preset", "reverse-position"), ("op", "add:pitch=2")], "reverse-position")])
def test_of_the_steps_before_a_follow_the_first_that_moved_the_notes_is_the_one_named(before, moved):
    assert refusal(lambda: refuse_follow_order(steps(*before, ("preset", "follow=| Am |")), key_given=False)) == (
        f"follow reads the chords the notes were played over, and {moved} has moved them: put follow first, or run it "
        "on the copy")


def test_a_humanize_step_built_with_no_value_moves_the_notes_as_its_default_does():
    given = [PresetStep("humanize", None, "humanize"), *steps(("preset", "follow=| Am |"))]
    assert refusal(lambda: refuse_follow_order(given, key_given=False)) == (
        "follow reads the chords the notes were played over, and humanize has moved them: put follow first, or run it "
        "on the copy")


@pytest.mark.parametrize("first", [("op", "add:velocity=10"), ("preset", "humanize=pos=0,vel=10,len=0")])
def test_follow_after_a_step_that_left_the_notes_where_they_were_is_taken(first):
    refuse_follow_order(steps(first, ("preset", "follow=| Am |")), key_given=False)


def test_a_preset_reading_the_key_after_follow_needs_the_key_named():
    after = steps(("preset", "follow=| Am |"), ("preset", "diatonic=1"))
    assert refusal(lambda: refuse_follow_order(after, key_given=False)) == (
        "diatonic reads the key the notes were in before follow moved them onto new chords: name the key with --key")
    refuse_follow_order(after, key_given=True)
    refuse_follow_order(steps(("preset", "follow=| Am |"), ("preset", "scale-quantize=A minor")), key_given=False)


@pytest.mark.parametrize("between", [[("preset", "legato")], [("op", "add:velocity=10")],
                                     [("preset", "legato"), ("preset", "staccato")]])
def test_a_preset_reading_the_key_is_refused_however_many_steps_after_the_follow(between):
    after = steps(("preset", "follow=| Am |"), *between, ("preset", "diatonic=1"))
    assert refusal(lambda: refuse_follow_order(after, key_given=False)) == (
        "diatonic reads the key the notes were in before follow moved them onto new chords: name the key with --key")


@pytest.mark.parametrize("speed", ["half-speed", "double-speed"])
@pytest.mark.parametrize("points", [list, tuple])
def test_a_preset_reading_changing_keys_after_a_speed_change_is_refused(speed, points):
    assert refusal(lambda: refuse_moved_keys(steps(("preset", speed), ("preset", "diatonic=1")), points(TWO_KEYS))) == (
        f"diatonic reads the file's key signatures at each note, and {speed} has moved the notes off them: put "
        f"diatonic first, or run it on the {speed} copy")


def test_a_preset_reading_the_key_after_a_speed_change_is_refused_with_change_key_reading_it_too():
    assert refusal(lambda: refuse_moved_keys(
        steps(("preset", "half-speed"), ("preset", "change-key=C major"), ("preset", "diatonic=1")), TWO_KEYS)) == (
        "change-key reads the file's key signatures at each note, and half-speed has moved the notes off them: put "
        "change-key first, or run it on the half-speed copy")


def change_key_moved(name):
    return (f"{name} reads the file's key signatures at each note, and change-key has moved the notes off them: put "
            f"{name} first")


# Targets in the file's mode, another mode, and a mode no key signature can say: the refusal does not turn on it.
TARGETS = ["change-key=D major", "change-key=E minor", "change-key=D dorian"]


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("reader, name", [("diatonic=-2", "diatonic"), ("scale-quantize", "scale-quantize")])
@pytest.mark.parametrize("between", [(), (("preset", "half-speed"),), (("preset", "double-speed"),),
                                     (("op", "add:pitch=2"),), (("preset", "change-key=G major"),),
                                     (("preset", "scale-quantize=A minor"),)])
@pytest.mark.parametrize("points", [list, tuple])
def test_a_preset_reading_changing_keys_after_change_key_is_refused_naming_change_key(target, reader, name, between,
                                                                                    points):
    given = steps(("preset", target), *between, ("preset", reader))
    assert refusal(lambda: refuse_moved_keys(given, points(TWO_KEYS))) == change_key_moved(name)


def test_the_docstring_says_what_is_refused_and_that_a_second_change_key_is_not():
    assert holds(refuse_moved_keys.__doc__ or "", "Refuse a preset reading a file's changing keys after a speed change "
                 "or a change-key has moved the notes off them.", "A change-key after a change-key is not refused: it "
                 "reads the one key the first changed to.")


def test_the_first_reader_after_change_key_is_the_one_named():
    given = steps(("preset", "diatonic=1"), ("preset", "change-key=D major"), ("preset", "scale-quantize"),
                  ("preset", "diatonic=1"))
    assert refusal(lambda: refuse_moved_keys(given, TWO_KEYS)) == change_key_moved("scale-quantize")


@pytest.mark.parametrize("given", [
    [("preset", "change-key=D major"), ("preset", "change-key=E minor")],
    [("preset", "change-key=D dorian"), ("preset", "half-speed"), ("preset", "change-key=A minor")],
    [("preset", "change-key=D major"), ("preset", "double-speed"), ("preset", "change-key=C major"),
     ("preset", "half-speed"), ("preset", "change-key=E minor")],
    [("preset", "change-key=E minor"), ("preset", "scale-quantize=A minor"), ("op", "add:pitch=2")],
])
def test_after_change_key_a_change_key_or_a_scale_quantize_with_its_own_key_is_taken(given):
    refuse_moved_keys(steps(*given), TWO_KEYS)


def test_presets_reading_the_key_before_change_key_are_taken():
    refuse_moved_keys(steps(("preset", "diatonic=1"), ("preset", "scale-quantize"), ("preset", "change-key=D major")),
                      TWO_KEYS)


@pytest.mark.parametrize("first, last", [("half-speed", "double-speed"), ("double-speed", "half-speed")])
def test_of_two_speed_changes_before_a_preset_reading_the_key_the_later_is_named(first, last):
    assert refusal(lambda: refuse_moved_keys(steps(("preset", first), ("preset", last), ("preset", "diatonic=1")),
                                             TWO_KEYS)) == (
        f"diatonic reads the file's key signatures at each note, and {last} has moved the notes off them: put diatonic "
        f"first, or run it on the {last} copy")


@pytest.mark.parametrize("keys", [None, Scale(9, "minor"), [(0, Scale(9, "minor")), (1920, Scale(9, "minor"))],
                                  ((0, Scale(1, "major", "C#")), (1920, Scale(1, "major", "Db")))])
@pytest.mark.parametrize("mover", ["half-speed", "change-key=E minor"])
def test_one_key_cannot_be_moved_off(keys, mover):
    refuse_moved_keys(steps(("preset", mover), ("preset", "diatonic=1")), keys)


@pytest.mark.parametrize("text, reads", [("diatonic=1", True), ("change-key=C major", True), ("scale-quantize", True),
                                         ("scale-quantize=A minor", False), ("humanize", False),
                                         ("follow=| Am |", False), ("reverse-pitch", False)])
def test_reads_key_is_a_preset_that_moves_notes_in_the_key_they_are_in(text, reads):
    assert reads_key(steps(("preset", text))[0]) is reads


def test_an_op_step_reads_no_key():
    assert reads_key(steps(("op", "add:pitch=2"))[0]) is False
