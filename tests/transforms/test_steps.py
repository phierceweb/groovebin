"""transforms.steps.apply_steps: a transform's steps over one Part — the selection carried by each note through every
step, a bass map's keyswitches held, change-key's source and follow's counts, and the tags a caller gave."""

import random

import pytest

from groovebin.events import Event, Note
from groovebin.harmony import Scale, chart, parse_key
from groovebin.maps import note_map
from groovebin.song import Part
from groovebin.timing import MeterMap
from groovebin.transforms import PartWording, apply_all, apply_steps, laid, parse_steps

PPQ, BAR = 960, 3840
FOUR = MeterMap(PPQ, ())
EZBASS = note_map("ezbass")
SWITCH = 28                         # an ezbass keyswitch; the map's range is 33-76


def note(tick, pitch, velocity=80, length=480, tag=None):
    return Note(tick, length, 1, pitch, velocity, tag=tag)


def steps(*given):
    return parse_steps(list(given), ppq=PPQ)


def fields(part):
    return [(n.tick, n.length, n.channel, n.pitch, n.velocity) for n in part.notes]


def test_the_notes_come_back_with_the_tags_they_came_with():
    part = Part(PPQ, [note(0, 60, tag="a"), note(480, 62, tag="b"), note(960, 64, tag="c")])
    got = apply_steps(part, steps(("preset", "reverse-position"), ("op", "add:velocity=5")), meters=FOUR).part
    assert {n.tag: (n.pitch, n.velocity) for n in got.notes} == {"a": (60, 85), "b": (62, 85), "c": (64, 85)}
    assert [n.tag for n in got.notes] == ["c", "b", "a"]


def test_a_selection_stays_with_its_notes_when_a_step_moves_them_past_others():
    part = Part(PPQ, [note(0, 60), note(240, 62), note(480, 64)])
    moved = steps(("op", "add:position=1/2")) + steps(("op", "add:velocity=10"))
    got = apply_steps(part, moved, meters=FOUR, selected=[0]).part
    assert fields(got) == [(240, 480, 1, 62, 80), (480, 480, 1, 64, 80), (1920, 480, 1, 60, 90)]


@pytest.mark.parametrize(("step", "bass_map"), [(("op", "add:velocity=5"), None), (("preset", "reverse-position"), None),
                                                (("op", "add:pitch=12"), EZBASS), (("preset", "reverse-pitch"), EZBASS)])
def test_a_selection_of_no_notes_leaves_every_note_as_it_was(step, bass_map):
    part = Part(PPQ, [note(0, SWITCH), note(0, 40), note(480, 45), note(960, 48)])
    assert fields(apply_steps(part, steps(step), meters=FOUR, bass_map=bass_map).part) != fields(part)
    assert fields(apply_steps(part, steps(step), meters=FOUR, bass_map=bass_map, selected=[]).part) == fields(part)


def test_a_bass_maps_keyswitches_keep_their_pitch_under_pitched_ops_and_reverse_pitch():
    part = Part(PPQ, [note(0, SWITCH), note(0, 40), note(480, 45), note(960, 48)])
    up = apply_steps(part, steps(("op", "add:pitch=12")), meters=FOUR, bass_map=EZBASS).part
    assert [n.pitch for n in up.notes] == [SWITCH, 52, 57, 60]
    flipped = apply_steps(part, steps(("preset", "reverse-pitch")), meters=FOUR, bass_map=EZBASS).part
    assert sorted((n.tick, n.pitch) for n in flipped.notes) == [(0, SWITCH), (0, 48), (480, 43), (960, 40)]
    assert [n.pitch for n in apply_steps(part, steps(("op", "add:pitch=12")), meters=FOUR).part.notes] == [SWITCH + 12, 52, 57, 60]


def test_with_no_bass_map_consecutive_ops_are_one_pass():
    part = Part(PPQ, [note(k * 240, 50 + k, 60 + k) for k in range(8)])
    pitch, velocity = steps(("op", "random:pitch=5"), ("op", "random:velocity=20"))[0].operations
    one_pass = apply_all(part, None, [pitch, velocity], seed=3, meters=FOUR)
    rng = random.Random(3)
    pitch_first = apply_all(apply_all(part, None, [pitch], seed=rng, meters=FOUR), None, [velocity], seed=rng, meters=FOUR)
    assert fields(one_pass) != fields(pitch_first)
    got = apply_steps(part, steps(("op", "random:pitch=5"), ("op", "random:velocity=20")), meters=FOUR, seed=3)
    assert fields(got.part) == fields(one_pass)


def test_change_key_reads_its_source_at_the_first_note_that_is_not_a_keyswitch():
    part = Part(PPQ, [note(0, SWITCH), note(2400, 45), note(2880, 47)])
    keys = [(0, Scale(9, "minor")), (1920, Scale(0, "major"))]
    to_d = steps(("preset", "change-key=D major"))
    got = apply_steps(part, to_d, meters=FOUR, keys=keys, bass_map=EZBASS).part
    assert fields(got) == fields(apply_steps(part, to_d, meters=FOUR, keys=Scale(0), bass_map=EZBASS).part)
    assert fields(got) != fields(apply_steps(part, to_d, meters=FOUR, keys=Scale(9, "minor"), bass_map=EZBASS).part)


@pytest.mark.parametrize(("then", "pitches"), [("diatonic=1", [57, 59, 60, 62, 64, 66, 67]),
                                               ("scale-quantize", [55, 57, 59, 60, 62, 64, 66]),
                                               ("change-key=D major", [50, 52, 54, 55, 57, 59, 61])])
def test_a_step_after_change_key_reads_the_key_it_changed_to(then, pitches):
    """C major's scale goes down a fourth to G major, its F now F#, a note C major lacks: read in C major, diatonic
    would keep it off the scale, scale-quantize would move it and the second change-key would go up a tone."""
    part = Part(PPQ, [note(k * 480, p) for k, p in enumerate((60, 62, 64, 65, 67, 69, 71))])
    to_g = ("preset", "change-key=G major")
    assert [n.pitch for n in apply_steps(part, steps(to_g), meters=FOUR, keys=Scale(0)).part.notes] == [
        55, 57, 59, 60, 62, 64, 66]
    got = apply_steps(part, steps(to_g, ("preset", then)), meters=FOUR, keys=Scale(0)).part
    assert [n.pitch for n in got.notes] == pitches


def test_after_a_change_key_the_key_is_no_longer_an_estimate():
    """An estimated C major, changed to A minor, moves nothing; the change to E minor then starts from A minor, a
    fourth down, where an estimate would be taken in the target's mode again."""
    part = Part(PPQ, [note(k * 480, p) for k, p in enumerate((57, 59, 60, 62, 64, 65, 67))])
    chain = steps(("preset", "change-key=A minor"), ("preset", "change-key=E minor"))
    got = apply_steps(part, chain, meters=FOUR, keys=Scale(0), estimated=True).part
    assert [n.pitch for n in got.notes] == [52, 54, 55, 57, 59, 60, 62]


def test_a_drum_map_holds_nothing():
    part = Part(PPQ, [note(0, 36), note(480, 38)])
    given = steps(("op", "add:pitch=2"), ("op", "add:velocity=3"))
    assert fields(apply_steps(part, given, meters=FOUR, bass_map=note_map("gm")).part) == fields(
        apply_steps(part, given, meters=FOUR).part)


def test_a_step_that_moves_a_played_note_onto_a_keyswitch_is_refused():
    part = Part(PPQ, [note(0, SWITCH + 24), note(480, 45)])
    with pytest.raises(ValueError) as caught:
        apply_steps(part, steps(("op", "add:pitch=-24")), meters=FOUR, bass_map=EZBASS)
    assert str(caught.value) == (f"note {SWITCH + 24} would move to {SWITCH}, an ezbass keyswitch: it would play an "
                                 "articulation, not a note")


def test_an_estimated_key_is_read_in_the_targets_mode():
    part = Part(PPQ, [note(0, 60), note(480, 62), note(960, 64), note(1440, 65)])
    to_e_dorian = steps(("preset", "change-key=E dorian"))
    estimated = apply_steps(part, to_e_dorian, meters=FOUR, keys=Scale(0), estimated=True).part
    assert fields(estimated) == fields(apply_steps(part, to_e_dorian, meters=FOUR, keys=Scale(2, "dorian")).part)
    assert fields(estimated) != fields(apply_steps(part, to_e_dorian, meters=FOUR, keys=Scale(0)).part)


def test_estimated_with_key_points_is_refused_and_with_one_scale_or_none_is_not():
    part, to_e_minor = Part(PPQ, [note(0, 60), note(480, 64)]), steps(("preset", "change-key=E minor"))
    with pytest.raises(ValueError) as caught:
        apply_steps(part, to_e_minor, meters=FOUR, keys=[(0, Scale(0))], estimated=True)
    assert str(caught.value) == "estimated takes one Scale, the key guessed from the notes, not key points"
    with pytest.raises(ValueError, match="estimated takes one Scale"):
        apply_steps(part, to_e_minor, meters=FOUR, keys=[], estimated=True)
    assert apply_steps(part, to_e_minor, meters=FOUR, keys=Scale(0), estimated=True).part.notes
    assert apply_steps(part, steps(("op", "add:pitch=1")), meters=FOUR, keys=None, estimated=True).part.notes


@pytest.mark.parametrize("index", [4, -1])
def test_a_selected_index_the_part_lacks_is_refused_as_apply_all_refuses_it(index):
    part = Part(PPQ, [note(k * 480, 60 + k) for k in range(4)])
    with pytest.raises(PartWording) as caught:
        apply_steps(part, steps(("op", "add:pitch=12")), meters=FOUR, selected=[3, index])
    assert str(caught.value) == f"note index {index} is not in the part's 4 note(s)"
    assert [n.pitch for n in apply_steps(part, steps(("op", "add:pitch=12")), meters=FOUR, selected=[3]).part.notes] == [
        60, 61, 62, 75]


def test_estimated_with_key_points_is_refused_before_a_selected_index_the_part_lacks():
    part = Part(PPQ, [note(k * 480, 60 + k) for k in range(4)])
    with pytest.raises(ValueError) as caught:
        apply_steps(part, steps(("preset", "change-key=E minor")), meters=FOUR, keys=[(0, Scale(0))], estimated=True,
                    selected=[3, 4])
    assert str(caught.value) == "estimated takes one Scale, the key guessed from the notes, not key points"


def test_an_estimated_key_has_no_place_in_a_scale_that_is_not_a_mode():
    target = parse_key("E blues")
    with pytest.raises(ValueError) as caught:
        apply_steps(Part(PPQ, [note(0, 60)]), steps(("preset", "change-key=E blues")), meters=FOUR, keys=Scale(0),
                    estimated=True)
    assert str(caught.value) == f"change-key to {target} needs the key the notes are in: give --key"


def test_follow_steps_add_up_what_they_could_not_keep():
    part = Part(PPQ, [note(0, 45, length=5000), note(960, 76), note(3740, 41, length=400), note(4800, 48, length=960),
                      note(5760, 45), note(5760, 48)])
    chords = laid(chart("| Am | F |"), FOUR, 2 * BAR)
    there_and_back = steps(("preset", "follow=| C | G |"), ("preset", "follow=| Am | F |"))
    got = apply_steps(part, there_and_back, meters=FOUR, chords=chords, bass_map=EZBASS)
    assert (got.anticipated, got.ringing, got.doubled, got.folded) == (2, 1, 0, 1)
    doubled = apply_steps(Part(PPQ, [note(0, 63), note(0, 64)]), steps(("preset", "follow=| Am |")), meters=FOUR,
                          chords=laid(chart("| C |"), FOUR, BAR))
    assert (doubled.anticipated, doubled.ringing, doubled.doubled, doubled.folded) == (0, 0, 1, 0)


def test_the_steps_that_read_a_key_or_chords_need_them():
    one = Part(PPQ, [note(0, 60)])
    with pytest.raises(ValueError, match="change-key needs the key the notes are in"):
        apply_steps(one, steps(("preset", "change-key=D major")), meters=FOUR)
    with pytest.raises(ValueError, match="follow needs the chords the notes were played over"):
        apply_steps(one, steps(("preset", "follow=| C |")), meters=FOUR)


def test_a_part_with_no_notes_comes_back_empty():
    got = apply_steps(Part(PPQ, []), steps(("op", "add:pitch=2"), ("preset", "follow=| C |")), meters=FOUR,
                      chords=laid(chart("| Am |"), FOUR, BAR))
    assert got.part.notes == () and (got.anticipated, got.ringing, got.doubled, got.folded) == (0, 0, 0, 0)


def test_the_input_part_is_left_as_it_was():
    part = Part(PPQ, [note(0, 60, tag="x"), note(480, 62, tag="y")])
    apply_steps(part, steps(("op", "add:pitch=2")), meters=FOUR)
    assert [(n.pitch, n.tag) for n in part.notes] == [(60, "x"), (62, "y")]


def test_apply_steps_with_no_seed_draws_as_seed_0_does():
    part = Part(PPQ, [note(k * 480, 60 + k) for k in range(8)])
    drawn = [fields(apply_steps(part, steps(("op", "random:velocity=30")), meters=FOUR, **seed).part)
             for seed in ({}, {"seed": 0}, {"seed": 1})]
    assert drawn[0] == drawn[1] != drawn[2]


def test_an_estimated_major_key_is_read_as_its_relative_minor_past_b_too():
    """E major's relative minor is C# (4 + 9 wraps past B to 1), Eb major's is C (3 + 9 lands on 12, which is 0):
    changed to its own relative minor, nothing moves."""
    for major, relative in ((4, "C# minor"), (3, "C minor")):
        part = Part(PPQ, [note(k * 480, 60 + major + s) for k, s in enumerate((0, 2, 4, 5, 7, 9, 11, 12))])
        got = apply_steps(part, steps(("preset", f"change-key={relative}")), meters=FOUR, keys=Scale(major),
                          estimated=True)
        assert fields(got.part) == fields(part)


def key_signature(tick, sharps):
    return Event(tick, bytes([0xFF, 0x59, 2, sharps & 0xFF, 0]))


def test_with_no_note_to_play_change_key_rewrites_the_signature_in_force_at_tick_0():
    """C major at tick 0 is the one in force and becomes D; G major one tick later moves by the same interval. A part
    with no note, and one holding only a keyswitch."""
    signed = [key_signature(0, 0), key_signature(1, 1)]
    for part in (Part(PPQ, [], signed), Part(PPQ, [note(0, SWITCH)], signed)):
        got = apply_steps(part, steps(("preset", "change-key=D major")), meters=FOUR, keys=Scale(0),
                          bass_map=EZBASS).part
        assert [e.data for e in got.events] == [key_signature(0, 2).data, key_signature(1, 3).data]
