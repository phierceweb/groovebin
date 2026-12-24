"""Helpers for the `generate --follow` command tests: a library of beats, riff files, what the file written plays."""

from mido import Message, MetaMessage, MidiFile, MidiTrack, bpm2tempo
from smf_bytes import csv_row, write_csv
from test_drum_picker import KICK, RIDE, SNARE, TOM, bars_file, mask

from groovebin.cli import main
from groovebin.library.groove import rhythm
from groovebin.library.index import build
from groovebin.maps import drum_map, note_map
from groovebin.midi import read
from groovebin.song import merged, meter_map

PPQ = 480
STEP = PPQ // 4
BAR = 16 * STEP
KEYSWITCH = next(p for p in range(128) if note_map("ezbass").is_keyswitch(p))
LANE = "x---....x-------"                                   # a rest over beat 2
NOTES = [(0, 4), (8, 8), (16, 4), (24, 8)]                  # the same, twice, as (step, steps)
PLAIN = [(mask(0), mask(8)), (mask(0, 10), mask(8))]        # the one pattern that leaves beat 2 empty
TWO = (mask(0, 8, 10, 14), mask(4, 12))                     # the one bar that strikes on every note of SIX
SIX = [(0, 2), (4, 2), (8, 2), (10, 2), (12, 2), (14, 2)]


HAT = 0x31


def bar(kicks, snares, hand=HAT):
    """A bar of kicks and snares on its steps, and the hand on 1 and 3."""
    return [(s * 240, KICK, 100) for s in kicks] + [(s * 240, SNARE, 96) for s in snares] + [(0, hand, 70), (1920, hand, 70)]


def library(folder):
    """Four patterns, all beats at 200 bpm, two at 400 and none at 1,000, the last tagged 400 bpm; a fill of twelve
    strokes, over the limit past 262 bpm."""
    fill = bars_file([(s * 320, TOM if s % 3 else SNARE, 100) for s in range(12)])
    rows = [csv_row(f"g/{name}.mid", "Grooves", variant, "Rock", "4/4", bpm, beat, "0.5", "0.7", data)
            for name, variant, bpm, beat, data in (
                ("plain", "Verse 01", "120", True, bars_file(bar([0], [8]), bar([0, 10], [8]))),
                ("verse", "Verse 02", "120", True, bars_file(bar([2, 8], [4, 12]), bar([0, 8, 10, 14], [4, 12]))),
                ("one", "Verse 03", "120", True, bars_file(bar([2, 8], [4, 12], RIDE))),
                ("two", "Verse 04", "400", True, bars_file(bar([0, 8, 10, 14], [4, 12], RIDE))),
                ("fill", "Fills 01", "120", False, fill))]
    db = folder / "lib.sqlite"
    build(db, csv_path=write_csv(folder / "lib" / "MidiDb.csv", rows), map_name="addictive-drums-2")
    return db




def track(spans, pitch=40, meta=()):
    """A track of ``(step, steps)`` notes, or ``(step, steps, pitch, velocity)``, after ``(tick, message)`` metas."""
    timed = [(tick, 0, message) for tick, message in meta]
    for start, length, *how in spans:
        note, velocity = how or (pitch, 90)
        timed.append((round(start * STEP), 2, Message("note_on", note=note, velocity=velocity)))
        timed.append((round((start + length) * STEP), 1, Message("note_off", note=note, velocity=0)))
    out, last = MidiTrack(), 0
    for tick, _, message in sorted(timed, key=lambda t: t[:2]):
        out.append(message.copy(time=tick - last))
        last = tick
    return out


def meter(num, den, tick=0):
    return tick, MetaMessage("time_signature", numerator=num, denominator=den)


def tempo(bpm, tick):
    return tick, MetaMessage("set_tempo", tempo=bpm2tempo(bpm))


def riff(path, *tracks):
    MidiFile(type=1, ticks_per_beat=PPQ, tracks=list(tracks)).save(path)
    return path



def runner(db, tmp_path, capsys):
    """Run `generate --follow VALUE …` on the library, -o beside it: (status, stdout lines, stderr, the song)."""
    def run(value, *options, out="out.mid"):
        rc = main([str(a) for a in ("generate", "--follow", value, "--seed", 3, "--db", db, "-o", tmp_path / out, *options)])
        text, err = capsys.readouterr()
        made = tmp_path / out
        return rc, text.splitlines(), err, read(made.read_bytes()) if rc == 0 else None
    return run



def played(song, bars):
    return [(b.kick, b.snare) for b in rhythm(merged(song).notes, meter_map(song), bars, "addictive-drums-2")]




def missed(song, riff_bars):
    """The steps, bar by bar, where the kicks and snares written and the riff's notes differ, read off the file: a
    stroke counts on the sixteenth nearest it, a bar with no riff note counts none."""
    kit, sixteenth = drum_map("addictive-drums-2"), song.ppq // 4
    struck = [set() for _ in riff_bars]
    for note in merged(song).notes:
        step = round(note.tick / sixteenth)
        if (kit.term(note.pitch) or "").split()[0] in ("kick", "snare") and step // 16 < len(riff_bars):
            struck[step // 16].add(step % 16)
    return sum(len(s ^ r) for s, r in zip(struck, riff_bars, strict=True) if r)

