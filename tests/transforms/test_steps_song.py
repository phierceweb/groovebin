"""transforms.steps.transform_song: a transform's steps over a song's tracks — where the key comes from, what each
track had selected, the key signatures a change-key leaves, and which refusal answers first."""

import random

import pytest
from doc_sentences import holds

from groovebin.events import Event, Note
from groovebin.harmony import SCALES, Scale, parse_key
from groovebin.maps import note_map
from groovebin.song import Part, Song, nested_overlaps
from groovebin.timing import MeterMap
from groovebin.transforms import PartWording, apply_steps, parse_select, parse_steps, transform_song

PPQ, BAR = 480, 1920
FOUR = MeterMap(PPQ, ())
EZBASS = note_map("ezbass")
C_MAJOR = [Note(k * 240, 240, 1, p, 80) for k, p in enumerate((48, 50, 52, 53, 55, 57, 59, 60))]


def note(tick, pitch, length=240, velocity=80):
    return Note(tick, length, 1, pitch, velocity)


def signature(tick, sharps, minor):
    return Event(tick, bytes([0xFF, 0x59, 2, sharps & 0xFF, int(minor)]))


def steps(*given):
    return parse_steps(list(given), ppq=PPQ)


def song(*parts):
    return Song(PPQ, 1, tuple(parts))


def fields(part):
    return [(n.tick, n.length, n.channel, n.pitch, n.velocity) for n in part.notes]


TO_D = steps(("preset", "change-key=D major"))


def test_the_key_is_the_text_given():
    got = transform_song(song(Part(PPQ, C_MAJOR)), TO_D, tracks=[0], key="A minor")
    assert (got.keys, got.key_from) == (Scale(9, "minor"), "given")


@pytest.mark.parametrize("given", [[("preset", "diatonic=1")], [("preset", "follow=| F |"), ("preset", "diatonic=1")]])
def test_a_key_given_as_empty_text_is_a_key_given_and_refused_as_no_key(given):
    with pytest.raises(ValueError) as caught:
        transform_song(song(Part(PPQ, C_MAJOR)), steps(*given), tracks=[0], key="")
    assert str(caught.value) == "'' is not a key: a note and a scale, such as A minor or F# dorian"


def test_without_a_key_given_the_key_is_the_files_signatures_from_every_track_each_point_once():
    signed = song(Part(PPQ, C_MAJOR, [signature(0, 0, True), signature(BAR, 1, False)]),
                  Part(PPQ, [], [signature(0, 0, True)]))
    got = transform_song(signed, TO_D, tracks=[0])
    assert (got.keys, got.key_from) == ([(0, Scale(9, "minor")), (BAR, Scale(7))], "signatures")


def test_with_no_signature_the_key_is_estimated_from_the_transformed_tracks_notes_as_a_major_key():
    got = transform_song(song(Part(PPQ, C_MAJOR), Part(PPQ, [note(0, 54, length=8 * BAR)])), TO_D, tracks=[0])
    assert (got.keys, got.key_from) == (Scale(0), "estimated")


def test_a_bass_maps_keyswitches_are_left_out_of_the_estimate():
    line = Part(PPQ, [*C_MAJOR, note(0, 18, length=16 * BAR)])
    assert transform_song(song(line), TO_D, tracks=[0], bass_map=EZBASS).keys == Scale(0)
    assert transform_song(song(line), TO_D, tracks=[0]).keys != Scale(0)


def test_no_step_that_reads_a_key_reads_none():
    got = transform_song(song(Part(PPQ, C_MAJOR)), steps(("op", "add:pitch=2")), tracks=[0], key="A minor")
    assert (got.keys, got.key_from, got.landed) == (None, None, None)


@pytest.mark.parametrize("kind", SCALES)
def test_a_scales_text_names_the_scale_it_came_from(kind):
    for tonic in range(12):
        assert parse_key(str(Scale(tonic, kind))) == Scale(tonic, kind)


def test_change_key_reads_the_key_at_the_first_note_of_any_transformed_track_that_is_not_a_keyswitch():
    late = Part(PPQ, [note(2 * BAR, 45), note(2 * BAR + 480, 57)], [signature(0, 0, True), signature(BAR, 0, False)])
    early = Part(PPQ, [note(0, 16), note(BAR + 240, 48)])
    got = transform_song(song(late, early), TO_D, tracks=[0, 1], bass_map=EZBASS)
    from_c = apply_steps(late, TO_D, meters=FOUR, keys=Scale(0), bass_map=EZBASS).part
    assert fields(got.song.tracks[0]) == fields(from_c)
    assert fields(got.song.tracks[0]) != fields(apply_steps(late, TO_D, meters=FOUR, keys=Scale(9, "minor")).part)
    with_ops = transform_song(song(late, Part(PPQ, [note(0, 50)])), TO_D, tracks=[0, 1])
    assert fields(with_ops.song.tracks[0]) == fields(apply_steps(late, TO_D, meters=FOUR, keys=Scale(9, "minor")).part)


def test_each_transformed_track_reports_how_many_notes_the_selection_took():
    three = song(Part(PPQ, [note(0, 40), note(240, 52), note(480, 60)]), Part(PPQ, [note(0, 36)]),
                 Part(PPQ, [note(0, 70), note(240, 30)]))
    louder = steps(("op", "add:velocity=1"))
    assert transform_song(three, louder, tracks=[0, 2]).tracks == ((0, 3), (2, 2))
    some = transform_song(three, louder, tracks=[0, 2], select=parse_select("pitch>=45", ppq=PPQ))
    assert some.tracks == ((0, 2), (2, 1))
    assert [n.velocity for n in some.song.tracks[0].notes] == [80, 81, 81]
    assert some.song.tracks[1] == three.tracks[1]


def test_a_selection_in_bars_and_one_in_milliseconds_pick_by_position():
    line = song(Part(PPQ, [note(0, 40), note(BAR, 41), note(2 * BAR, 43)], [Event(0, b"\xff\x51\x03\x07\xa1\x20")]))
    assert transform_song(line, steps(("op", "add:pitch=1")), tracks=[0],
                          select=parse_select("position=2", ppq=PPQ, times=True)).tracks == ((0, 1),)
    by_time = transform_song(line, steps(("op", "add:pitch=1")), tracks=[0],
                             select=parse_select("position=0:01-0:03", ppq=PPQ, times=True))
    assert [n.pitch for n in by_time.song.tracks[0].notes] == [40, 42, 43]


def test_one_random_generator_is_drawn_on_across_the_tracks_in_order():
    a, b = Part(PPQ, [note(k * 240, 50) for k in range(6)]), Part(PPQ, [note(k * 240, 60) for k in range(6)])
    jitter = steps(("op", "random:velocity=30"))
    got = transform_song(song(a, b), jitter, tracks=[0, 1], seed=7)
    rng = random.Random(7)
    assert [fields(t) for t in got.song.tracks] == [fields(apply_steps(p, jitter, meters=FOUR, seed=rng).part)
                                                     for p in (a, b)]


def test_nested_pairs_are_counted_after_the_steps():
    pair = Part(PPQ, [note(0, 60, length=960), note(240, 60, length=240)])
    got = transform_song(song(pair, pair), steps(("op", "add:velocity=1")), tracks=[0, 1])
    assert got.nested == 2 * len(nested_overlaps(pair)) > 0


def test_a_change_of_mode_counts_the_signatures_in_other_keys_it_left_and_the_other_tracks_with_signatures():
    signed = song(Part(PPQ, C_MAJOR, [signature(0, 0, False), signature(BAR, 1, False)]),
                  Part(PPQ, [], [signature(0, 0, False)]), Part(PPQ, [note(0, 36)]))
    minor = transform_song(signed, steps(("preset", "change-key=A minor")), tracks=[0])
    assert (minor.landed, minor.left, minor.others) == (Scale(9, "minor"), 1, (1,))
    moved_first = transform_song(signed, steps(("preset", "change-key=D major"), ("preset", "change-key=A minor")),
                                 tracks=[0])
    assert (moved_first.landed, moved_first.left) == (Scale(9, "minor"), 0)
    for same_mode in ("C major", "D major"):
        assert transform_song(signed, steps(("preset", f"change-key={same_mode}")), tracks=[0]).left == 0
    assert transform_song(signed, TO_D, tracks=[0, 1]).others == ()
    already = song(Part(PPQ, C_MAJOR, [signature(0, 0, False), signature(BAR, 0, True), signature(2 * BAR, 1, False)]))
    assert transform_song(already, steps(("preset", "change-key=A minor")), tracks=[0]).left == 1
    late = song(Part(PPQ, C_MAJOR, [signature(BAR, 0, True), signature(2 * BAR, 1, False)]))
    assert transform_song(late, steps(("preset", "change-key=C major")), tracks=[0]).left == 1


def test_the_tracks_given_are_indices_into_the_song_each_once():
    two = song(Part(PPQ, C_MAJOR), Part(PPQ, []))
    for bad, said in (([2], "track index 2 is not in the song, which holds 2 track(s)"),
                      ([-1], "track index -1 is not in the song, which holds 2 track(s)"),
                      ([0, 0], "track index 0 is given twice")):
        with pytest.raises(ValueError) as caught:
            transform_song(two, steps(("op", "add:pitch=1")), tracks=bad)
        assert str(caught.value) == said


ORDER = {
    "the steps' order before the selection": (
        [("op", "add:position=1/16"), ("preset", "follow=| C |")], {"select": "position=0.5-1", "chords": "| Am |"},
        "follow reads the chords the notes were played over, and add:position has moved them: put follow first, or "
        "run it on the copy"),
    "the selection before the key": (
        [("preset", "diatonic=1")], {"select": "position=0.5-1", "key": "H minor"},
        "bar 0.5 is before bar 1, where a part starts"),
    "the key before the chords": (
        [("preset", "follow=| C |"), ("preset", "diatonic=1")], {"key": "H minor", "chords": "| Am | x |"},
        "'H' is not a note name"),
    "an estimate before the tracks": (
        [("preset", "diatonic=1"), ("op", "add:pitch=-24")], {"tracks": [0], "map": True},
        "no key to move notes in: the file has no key signature and too few pitch classes to estimate one; give --key"),
    "the moved keys before the tracks": (
        [("preset", "half-speed"), ("preset", "diatonic=1"), ("op", "add:pitch=-24")], {"signed": True, "map": True},
        "diatonic reads the file's key signatures at each note, and half-speed has moved the notes off them: put "
        "diatonic first, or run it on the half-speed copy"),
    "the keys change-key moved off before the tracks": (   # note 40 goes to 38, 40, then 16, an ezbass keyswitch
        [("preset", "change-key=G major"), ("preset", "diatonic=1"), ("op", "add:pitch=-24")],
        {"signed": True, "map": True},
        "diatonic reads the file's key signatures at each note, and change-key has moved the notes off them: put "
        "diatonic first"),
    "the chords before the tracks": (
        [("preset", "follow=| C |"), ("op", "add:pitch=-24")], {"chords": "| Am | x |", "map": True}, "--chords: "),
    "the first track before the next": (
        [("op", "add:pitch=-24")], {"tracks": [0, 1], "map": True},
        "note 40 would move to 16, an ezbass keyswitch: it would play an articulation, not a note"),
}


def test_the_docstring_names_the_order_with_the_keys_a_speed_change_or_a_change_key_moved_off():
    assert holds(transform_song.__doc__ or "", "Refused, in this order: a track index out of range or given twice, the "
                 "steps' order (`refuse_follow_order`), the selection's positions, the key, the file's changing keys "
                 "after a speed change or a change-key (`refuse_moved_keys`), the chords, then each track's steps.")


@pytest.mark.parametrize("case", ORDER)
def test_of_two_refusals_one_input_reaches_the_earlier_answers(case):
    given, options, said = ORDER[case]
    events = [signature(0, 0, True), signature(BAR, 1, False)] if options.get("signed") else []
    two = song(Part(PPQ, [note(0, 40), note(BAR, 40)], events), Part(PPQ, [note(0, 41)]))
    with pytest.raises(ValueError) as caught:
        transform_song(two, steps(*given), tracks=options.get("tracks", [0]),
                       select=parse_select(options["select"], ppq=PPQ, times=True) if "select" in options else None,
                       key=options.get("key"), chords=options.get("chords"),
                       bass_map=EZBASS if options.get("map") else None)
    assert str(caught.value).startswith(said) if said.endswith(" ") else str(caught.value) == said
    if case == "the selection before the key":
        assert type(caught.value) is PartWording


C_THEN_G = [signature(0, 0, False), signature(BAR, 1, False)]


@pytest.mark.parametrize("reader", ["diatonic=1", "scale-quantize"])
def test_a_preset_reading_the_files_changing_keys_after_change_key_is_refused(reader):
    name = reader.partition("=")[0]
    with pytest.raises(ValueError) as caught:
        transform_song(song(Part(PPQ, C_MAJOR, C_THEN_G)), steps(("preset", "change-key=A minor"), ("preset", reader)),
                       tracks=[0])
    assert str(caught.value) == (f"{name} reads the file's key signatures at each note, and change-key has moved the "
                                 f"notes off them: put {name} first")


@pytest.mark.parametrize("events, key", [(C_THEN_G, "C major"), ([signature(0, 0, False), signature(BAR, 0, False)],
                                                                  None), ([], None)])
def test_after_change_key_one_key_is_read_by_a_later_preset(events, key):
    after = steps(("preset", "change-key=D major"), ("preset", "diatonic=1"))
    got = transform_song(song(Part(PPQ, C_MAJOR, events)), after, tracks=[0], key=key)
    assert [n.pitch for n in got.song.tracks[0].notes] == [52, 54, 55, 57, 59, 61, 62, 64]


def test_an_estimated_key_is_taken_in_change_keys_target_mode():
    got = transform_song(song(Part(PPQ, C_MAJOR)), steps(("preset", "change-key=E dorian")), tracks=[0])
    from_d_dorian = apply_steps(Part(PPQ, C_MAJOR), steps(("preset", "change-key=E dorian")), meters=FOUR,
                                keys=Scale(2, "dorian")).part
    assert fields(got.song.tracks[0]) == fields(from_d_dorian)


def test_no_track_given_transforms_nothing():
    signed = song(Part(PPQ, C_MAJOR, [signature(0, 0, False)]))
    got = transform_song(signed, TO_D, tracks=[])
    assert (got.song, got.tracks, got.landed, got.others) == (signed, (), None, (0,))


def test_transform_song_with_no_seed_draws_as_seed_0_does():
    line = song(Part(PPQ, C_MAJOR))
    drawn = [[n.velocity for n in transform_song(line, steps(("op", "random:velocity=30")), tracks=[0], **seed)
              .song.tracks[0].notes] for seed in ({}, {"seed": 0}, {"seed": 1})]
    assert drawn[0] == drawn[1] != drawn[2]


def test_with_no_note_to_play_change_key_rewrites_the_signatures_from_the_one_at_tick_0_and_counts_what_it_left():
    """The second signature sits one tick after tick 0; a track with no note, and one holding only a keyswitch."""
    for kit, notes in ((None, []), (EZBASS, [note(0, 16)])):
        major = song(Part(PPQ, notes, [signature(0, 0, False), signature(1, 1, False)]))
        got = transform_song(major, TO_D, tracks=[0], bass_map=kit)
        assert [e.data for e in got.song.tracks[0].events] == [signature(0, 2, False).data, signature(1, 3, False).data]
        moded = song(Part(PPQ, notes, [signature(0, 0, False), signature(1, 0, True)]))
        assert transform_song(moded, steps(("preset", "change-key=D minor")), tracks=[0], bass_map=kit).left == 1


def test_with_no_change_key_run_no_signature_is_counted_as_left():
    """No change-key step, and a change-key over no track."""
    signed = song(Part(PPQ, C_MAJOR, [signature(0, 0, False)]))
    assert transform_song(signed, steps(("op", "add:pitch=2")), tracks=[0]).left == 0
    assert transform_song(signed, steps(("preset", "change-key=A minor")), tracks=[]).left == 0
