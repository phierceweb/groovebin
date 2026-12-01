"""A bassline by rules with a push: a note in the eighth before a change plays the new bass note."""

from bass_fixture import BAR, PPQ, kicks, rested, spans

from groovebin.library.bass_rules import bass_line


def test_a_push_plays_the_new_chord_in_the_last_eighth():
    args = dict(seed=1, approach=0, root_only=True)
    plain = bass_line(kicks(0, BAR - 480, BAR), [], spans("| Am | F |"), PPQ, **args)
    pushed = bass_line(kicks(0, BAR - 480, BAR), [], spans("| Am | F |"), PPQ, push=True, **args)
    assert [n.pitch % 12 for n in plain.notes] == [9, 9, 5]
    assert [n.pitch % 12 for n in pushed.notes] == [9, 5, 5]
    assert [n.tick for n in pushed.notes] == [n.tick for n in plain.notes] and pushed.pushes == 1


def test_a_push_adds_no_note_and_leaves_earlier_notes_alone():
    line = bass_line(kicks(0, BAR - 960, BAR), [], spans("| Am | F |"), PPQ, seed=1, approach=0, root_only=True, push=True)
    assert [(n.tick, n.pitch % 12) for n in line.notes] == [(0, 9), (BAR - 960, 9), (BAR, 5)] and line.pushes == 0


def test_a_push_takes_a_stroke_played_just_ahead_of_the_eighth():
    line = bass_line(kicks(0, BAR - 480 - 30, BAR), [], spans("| Am | F |"), PPQ, seed=1, approach=0, root_only=True, push=True)
    assert [n.pitch % 12 for n in line.notes] == [9, 5, 5]


def test_a_pushed_change_with_no_stroke_on_it_gets_no_note_of_its_own():
    args = dict(seed=1, approach=0, root_only=True)
    plain = bass_line(kicks(0, BAR - 480), [], spans("| Am | F |"), PPQ, **args)
    pushed = bass_line(kicks(0, BAR - 480), [], spans("| Am | F |"), PPQ, push=True, **args)
    assert [(n.tick, n.pitch % 12) for n in plain.notes] == [(0, 9), (BAR - 480, 9), (BAR, 5)]
    assert [(n.tick, n.pitch % 12) for n in pushed.notes] == [(0, 9), (BAR - 480, 5)]
    assert (pushed.pushes, pushed.on_changes) == (1, 1)


def test_a_pushed_change_keeps_the_stroke_that_is_on_it():
    line = bass_line(kicks(0, BAR - 480, BAR), [], spans("| Am | F |"), PPQ, seed=1, approach=0, root_only=True, push=True)
    assert [n.tick for n in line.notes] == [0, BAR - 480, BAR]


def test_a_note_is_pushed_once_onto_the_first_change_after_it():
    line = bass_line(kicks(0, 2850), [], spans("| C C C C C C C D E |", 1), PPQ, seed=1, approach=0, push=True)
    assert [(n.tick, n.pitch % 12) for n in line.notes] == [(0, 0), (2850, 2), (3413, 4)]
    assert (line.pushes, line.on_changes) == (1, 2)


def test_two_notes_in_one_changes_eighth_are_two_pushes():
    line = bass_line(kicks(0, BAR - 480, BAR - 240, BAR), [], spans("| Am | F |"), PPQ, seed=1, approach=0,
                     root_only=True, push=True)
    assert [n.pitch % 12 for n in line.notes] == [9, 5, 5, 5] and line.pushes == 2


def test_the_first_note_after_a_rest_keeps_its_chord_and_is_not_pushed():
    line = bass_line(kicks(BAR + 1720), [], rested("| - A | A D |"), PPQ, seed=1, approach=0, push=True)
    assert [(n.tick, n.pitch % 12) for n in line.notes] == [(BAR + 1720, 9), (BAR + 1920, 2)] and line.pushes == 0


def test_a_note_already_on_the_new_bass_note_is_not_a_push():
    args = (kicks(0, BAR - 480, BAR), [], spans("| Am | E |"), PPQ)
    plain = bass_line(*args, seed=6, approach=0)
    pushed = bass_line(*args, seed=6, approach=0, push=True)
    assert [n.pitch % 12 for n in plain.notes] == [9, 4, 4]   # seed 6 draws Am's fifth, E, for the eighth
    assert pushed.notes == plain.notes and pushed.pushes == 0


def test_a_change_reached_early_by_chance_still_gets_no_note_of_its_own():
    pushed = bass_line(kicks(0, BAR - 480), [], spans("| Am | E |"), PPQ, seed=6, approach=0, push=True)
    assert [(n.tick, n.pitch % 12) for n in pushed.notes] == [(0, 9), (BAR - 480, 4)] and pushed.pushes == 0


def test_a_snare_on_a_pushed_change_with_no_note_of_its_own_is_left_open_for_a_mute():
    args = (kicks(0, BAR - 480), [BAR], spans("| Am | F |"), PPQ)
    options = dict(seed=1, approach=0, root_only=True, mute=15)
    plain, pushed = bass_line(*args, **options), bass_line(*args, push=True, **options)
    assert plain.mutes == 0 and [(n.tick, n.pitch) for n in plain.notes] == [(0, 33), (BAR - 480, 33), (BAR, 29)]
    assert pushed.mutes == 1 and [(n.tick, n.pitch) for n in pushed.notes] == [(0, 33), (BAR - 480, 29), (BAR, 15)]
