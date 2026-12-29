# Using groovebin

Every command and flag. For what groovebin can do, in plain words, see [capabilities.md](capabilities.md); for five
jobs from start to finish, each command with what it prints, the [cookbook](cookbook.md); for the Python library,
[api.md](api.md).

## Table of contents

- [Install](#install)
- [Commands](#commands)
  - [groovebin remap](#groovebin-remap)
  - [groovebin notes](#groovebin-notes)
  - [groovebin diff](#groovebin-diff)
  - [groovebin tempo](#groovebin-tempo)
  - [groovebin key](#groovebin-key)
  - [groovebin transform](#groovebin-transform)
  - [groovebin feel](#groovebin-feel)
  - [groovebin anchors](#groovebin-anchors)
  - [groovebin roots](#groovebin-roots)
  - [groovebin analyze](#groovebin-analyze)
  - [groovebin bass](#groovebin-bass)
  - [groovebin index](#groovebin-index)
  - [groovebin search](#groovebin-search)
  - [groovebin show](#groovebin-show)
  - [groovebin generate](#groovebin-generate)
  - [groovebin arrange](#groovebin-arrange)
- [Note maps](#note-maps)
- [What a read and write keeps](#what-a-read-and-write-keeps)

## Install

    pip install groovebin
    groovebin --version

groovebin needs Python 3.12 or newer. From a checkout, for development:

    bin/run setup
    bin/run groovebin --version

## Commands

`groovebin --version` prints the installed version. A MIDI file a command reads or writes is a Standard
MIDI File, format 0 or 1. An error is one line on stderr and exit status 1 (2 for `groovebin diff`, whose 1 means the files
differ); a malformed command line prints its usage and exits 2. Text from the command line that holds a character Python does not count as printable
(`str.isprintable`), a tab or a line break among them, is shown in quotes as `repr` writes it, on stdout and in an
error: as typed, or the part of it a refusal names, or as the file name of a path typed, but `--db`, `--csv` and
`index`'s folder as `pathlib` writes them. Python's usage error for an abbreviated flag that could match several
flags shows it as typed, with any value after its `=`. The names `index`, `search` and `show` print from an index
are shown the same way as text from the command line. In an error that exits 1, any other character
`str.splitlines` breaks a line at is written as `repr` escapes it.

### groovebin remap

    groovebin remap IN.mid --from gm --to addictive-drums-2 -o OUT.mid

Translates each note's pitch, and each polyphonic aftertouch key, from one note map to another
and writes a new file. Every other event, and each note's timing, channel and velocities, is
written back unchanged. A note with no counterpart in the destination map is counted in the report and
keeps its pitch, or with `--unmapped drop` is left out along with its aftertouch — a kept pitch can
land on an unrelated sound in the destination (a cymbal choke on a GM cuica).

| Flag | |
|---|---|
| `--from MAP` | the drum map the notes follow now (required) |
| `--to MAP` | the drum map to translate them to; must differ from `--from` (required) |
| `-o`, `--out FILE` | the file to write (required); never the input |
| `--channel N` | remap only notes on channel N, 1–16; repeat for more channels |
| `--track N` | remap only track N, counting from 1; repeat for more tracks |
| `--unmapped keep\|drop` | a note with no counterpart keeps its pitch (default) or is dropped |
| `--force` | replace an existing `--out` file |

Notes or polyphonic aftertouch on more than one channel are refused unless `--channel` says which to
translate, so a drum map never rewrites a bass or keys part; `--track` alone is enough when the named
tracks use one channel. With both, only the named channels on the named tracks change.

The report names what it could not translate, and names each destination note that more than one source
pitch lands on — including a kept pitch a translated one arrives at, which `--unmapped drop` avoids.
A channel is one instrument however many tracks drive it, so pitches that meet on one channel fold even
from different tracks; the same pitch on two channels is two voices and does not. It says, on
lines of their own, how many note-offs in the input found more than one note of their pitch open, so
that the lengths are one reading of the file, and how many pairs of one pitch the remap left overlapping
so that one starts inside the other and ends before it (a many-to-one translation can do that): a reader
closes the earlier note first, so those two lengths read back swapped. It also says how many note-offs
with no note before them the file dropped on read. All three count the whole file, not just the tracks
`--track` named: every track is written back.

### groovebin notes

    groovebin notes IN.mid --map drum-kit-designer

Lists the file's format, PPQ, starting tempo and meter, and the key signature it starts in when it has one,
then each track's notes with bar position, time (`m:ss.mmm`, each stretch at its own tempo), channel, pitch,
velocity and length. A time signature the file's PPQ cannot hold in whole ticks, or one too short to read, or
one with a zero numerator or a denominator past 64, cannot be counted in: the listing says how many were
skipped, and bars follow the meters that remain. A key signature that is not two bytes, has more than seven
sharps or flats, or a mode other than major or minor is skipped, and the listing says how many; so is a tempo
event of 0 or not three bytes long. The lengths listed are the ones first-in-first-out pairing chose: where a
note-off found more than one note of its pitch open, or the file dropped a note-off with no note before it, the
listing says how many, as `groovebin remap` does.

| Flag | |
|---|---|
| `--map MAP` | name each note's stroke from this map (`-` when the map has none) |
| `--track N` | list only track N, counting from 1; repeat for more tracks |

### groovebin diff

    groovebin diff A.mid B.mid --map gm

Says exactly where two MIDI files differ: every note (start, length, channel, pitch, velocity and note-off velocity),
every other event, the order of what shares a tick, and each track's end, as a read keeps them ([What a read and write
keeps](#what-a-read-and-write-keeps)). It writes nothing and allows no tolerance: a note moved by one tick, or
re-pitched by `groovebin remap`, is one note only in the first file and one only in the second.

`diff` exits 0 when it finds no difference, 1 when it finds one, and 2 when it could not compare them. It also exits 2
if its output pipe closes before it has written everything. Two files that differ only in their bytes are the same,
and the line says the bytes differ unless `--track` limits the comparison.

    old.mid -> new.mid: 1 note(s) changed, 1 only in the first, 1 only in the second, 2 other event(s) differ
    track 1: 2 other event(s) differ
      - bar    1.000  tempo 120 bpm
      + bar    1.000  tempo 100 bpm
    track 2 'Drums': 1 of 4 note(s) changed (1 velocity), 1 only in the first, 1 only in the second
      ~ bar    1.000  ch 10  note  36  vel 100 -> 112  Bass Drum 1
      - bar    1.125  ch 10  note  42  vel  70  len     60  Closed Hi Hat
      + bar    1.125  ch 10  note  46  vel  70  len     60  Open Hi-Hat

The first line counts what differs. Then come the format, PPQ and track count where they differ, and each track that
differs, its lines in time order: `~` a note in both files with what changed, `-` a note or event only in the first
file, `+` only in the second. Every line under a track is a difference, and the lines account for every note and event: the first
file, less what is only in it, plus what is only in the second, with each changed note's fields set, holds the second
file's notes and events.

- Bars are each file's own, as `groovebin notes` prints them. Positions and lengths are compared in quarter notes, so
  the same music at PPQ 480 and at 960 differs only in its `PPQ` line.
- Tracks are paired by number. A track one file alone holds is one line with its counts.
- An order line marks a tick whose events, or whose unchanged notes of one pitch and length, a read keeps in another
  order.
- Lines that would read the same, and a `~` line that could stand for another note of its tick, channel and pitch,
  end with what they stand for in brackets: a note's tick, velocity, length and note-off velocity, or an event's tick
  and bytes.

`--json` gives the same as data: `same`, `bytes_differ`, `format`, `ppq` and `track_count` as `[first, second]`
where they differ (else `null`), `tracks_only_first` and `tracks_only_second`, and in `tracks` each track both files
hold that differs, with its `changed`, `only_first`, `only_second`, `events_only_first`, `events_only_second`,
`reordered`, `notes_reordered` and `end`, each note and event at its tick and bar in its own file.

| Flag | |
|---|---|
| `--map MAP` | name each note's stroke, or keyswitch, from this map (`-` where it names none) |
| `--track N` | compare only track N, counting from 1; repeat for more tracks. The format, PPQ and track count are compared all the same |
| `--json` | the differences as JSON |

### groovebin tempo

    groovebin tempo IN.mid
    groovebin tempo IN.mid --set 100@9 --ramp 17-25:100-132 -o OUT.mid

Lists a file's tempo points, each with its bar and its time in minutes and seconds. A run of three or more
points at most a quarter note apart whose tempo never turns back, ends where it did not start, and keeps to a
straight line prints as one ramp. A tempo event of 0, or not three bytes long, is skipped and counted. With
`--set` or `--ramp` it writes a copy: every tempo event leaves every track and the new tempo map goes into track
1, the conductor track of a format 1 file; every other event is kept, and a skipped tempo event is left out. An
edit first writes the tempo in force at the file's start as a point there, so the bars before the edit keep their
timing. Edits apply in the order given.

| Flag | |
|---|---|
| `--set BPM@BAR` | this tempo from that bar line until the next tempo point; a point already on that line is replaced |
| `--ramp BAR-BAR:BPM-BPM[/STEP]` | the points from the first bar line through the second replaced by a ramp, a point every STEP (a note value such as `1/16`, `1/8t` or `1/8.`, or ticks; default `1/16`; at most a quarter note, and shorter than the bars' span), ending on the second tempo |
| `-o`, `--out FILE` | the file to write; needed with `--set` or `--ramp`, never the input |
| `--force` | replace an existing `--out` file |

### groovebin key

    groovebin key ezbass-line.mid --map ezbass
    groovebin key IN.mid --set "A minor@1" --set "C major@17" -o OUT.mid

Lists a file's key signatures with their bars, then the scale its notes hold: Krumhansl and Kessler's key
profiles against each pitch class's held length, named as a major key and its relative minor, since notes alone
seldom say which of the two is home. With `--set` it writes a copy whose key signatures are the file's own plus
those set — one set on a bar line that already has one replaces it — all in track 1; no note moves. A file's key
signature says only major or minor, so `--set` takes those; the tonic's spelling is kept (`Gb` writes six flats,
`F#` six sharps). A key signature it cannot read is skipped and counted, and left out of a written copy.

| Flag | |
|---|---|
| `--set KEY@BAR` | a major or minor key from that bar line, e.g. `"A minor@1"` or `"Bb@9"`; repeat for more |
| `--map MAP` | the bass map the notes follow; its keyswitches stay out of the scale; a drum map is refused |
| `--track N` | find the scale in track N only, counting from 1; repeat for more tracks |
| `-o`, `--out FILE` | the file to write; needed with `--set`, never the input |
| `--force` | replace an existing `--out` file |

### groovebin transform

    groovebin transform IN.mid -o OUT.mid --select "pitch=36-47,velocity<40" --op add:velocity=10
    groovebin transform IN.mid -o OUT.mid --track 2 --preset humanize --seed 7
    groovebin transform ezbass-line.mid -o OUT.mid --track 2 --map ezbass --preset change-key="E minor"
    groovebin transform --presets

Logic's Transform window on a file: `--select` picks notes by their fields, each `--op` changes one field of
every selected note, and a `--preset` is a named set of operations with one value. Notes outside the
selection, and every other event, are written back unchanged, and a selected note keeps every field no
operation names. The selection is read once, from the file as it was; every step works on those notes.
Consecutive `--op` flags apply in one pass, each reading the note as it was (a second operation on one field
reads the first's result), but with a bass map their pitch operations go first, in a pass of their own over the
selected notes that are not keyswitches, and the others follow in a second pass over every selected note; each
`--preset` is its own pass. A field an operation writes is held to its range —
pitch 0–127, velocity 1–127, channel 1–16, a length of at least one tick — and a note that would move before
the track's start is refused. As `groovebin remap` does, it says apart how many note-offs in the input found
more than one note of their pitch open and how many pairs of one pitch the result leaves nested inside one
another, since a reader pairs note-offs first in, first out and those lengths read back swapped. It also says how many
note-offs with no note before them the file dropped on read, as `groovebin remap` does, how many time
signatures were skipped, as `groovebin notes` does, and, when `--select` gives a time, how many tempo events. Each
counts the whole file, not just the tracks `--track` named.

A condition is `FIELD=VALUE`, `FIELD=LO-HI`, or `FIELD` with `<`, `<=`, `>`, `>=` or `!=` and a value; several are
joined by commas and must all hold. The fields: `position` in bars, where a whole number means the whole bar
(`9-12` runs from bar 9's line up to bar 13's, `9.5` is that spot; bar 1 is the first), or a time from the file's
start, `1:05.5` or `65.5s`, to the millisecond: each note's time is read through the file's tempo to the millisecond
`groovebin notes` prints, so a time it printed picks that note (a range is bars or times at both ends, and takes in
both); `pitch`; `velocity`; `length` in ticks (`240`, `240t`) or as a note value
(`1/16`; a triplet `1/16t`, two thirds of it; a dotted `1/16.`, one and a half times it; refused where the file's PPQ
cannot hold it in whole ticks); `channel`.

An operation is `OP:FIELD[=VALUE]`: `set`, `add`, `mul` (a factor), `min` (raise what is below), `max` (cut what
is above), `random` (±VALUE, uniform), `flip` (mirror around VALUE), `quantize` (a position to the nearest VALUE
grid line of its bar, a length to the nearest multiple of VALUE ticks and never less than VALUE), `crescendo`
(`LO..HI` ramped across the selection by position), `exp` (a velocity curve exponent), `reverse` (no value: the
selection's span mirrored, first for last). Position and length values are ticks or note values as above; one past the 268435455 ticks
a file can hold is refused as it is read, and so is a gap the result would leave between two events. `exp` takes velocity
only; `crescendo` and `reverse` take position, pitch, velocity or length, not channel. A `LO..HI` velocity
band is 1–127.

| Preset | Value | Does |
|---|---|---|
| `humanize` | `pos=10t,vel=8,len=5` (name any subset; the rest keep these) | each note's position, velocity and length moved at random within those |
| `fixed-velocity` | velocity, required | every selected note at one velocity |
| `velocity-limit` | `20..110` | velocities held inside the band |
| `random-velocity` | `20` | each velocity moved by up to ±N |
| `crescendo` | `40..120` | velocities ramped from LO at the first selected note to HI at the last |
| `reverse-position` | — | positions mirrored, first for last |
| `reverse-pitch` | a pivot note, optional | pitches mirrored around the pivot, else around the selection's lowest and highest |
| `exp-velocity` | `1.5` | velocities through a power curve; above 1 softens the middle |
| `fixed-length`, `max-length`, `min-length` | ticks or a note value, required | one length; longer notes cut; shorter notes stretched |
| `half-speed`, `double-speed` | — | every position and length doubled or halved — the whole track, events too; no `--select` |
| `legato` | `100%` | each note lasts that share of the way to the next note's start (100% touches it, more overlaps) |
| `staccato` | `50%` | each note's length times that share |
| `swing` | `58%[:1/16]`, a straight grid | notes on the grid, every second grid line of the bar late by grid × (2·swing − 1); 50% is straight; no `--select` |
| `scale-quantize` | a key, optional | notes outside the key moved to the nearer scale note inside 0–127, down when both are as near |
| `diatonic` | steps, required (`+2`, `-1`) | notes moved along the key's scale; a note outside it keeps its offset above the scale note below it |
| `change-key` | a key, required | every note to its degree in the new key, the shorter way round (down at a tritone); the whole track; no `--select` |
| `follow` | a chart, required, as `--chords` takes it | notes moved onto the chart's chords, each by its place in the chord it was played over |

A key is a note and a scale — `A minor`, `F# dorian`, `Bb` for B-flat major — from major, minor, dorian, phrygian,
lydian, mixolydian, locrian, harmonic-minor, melodic-minor, major-pentatonic, minor-pentatonic and blues. The key
the notes are in is `--key` when given, else the file's key signatures, each from its own bar, else one estimated
from the transformed tracks' notes, which names a major key and its relative minor; the run says which on its first
line; it says too how many key signatures it could not read. `scale-quantize=KEY` needs none of these, and `--key`
is refused when no preset reads it. After `half-speed` or `double-speed` with no `change-key` before them, a preset
that reads the file's key signatures is refused when they change key, since the notes have moved off them: put the
preset first, or run it on the copy. After `change-key`, `diatonic` and a `scale-quantize` with no key of its own
are refused when the key is the file's key signatures and they change key: put them first. `change-key` reads one
key for the whole run, the one in force at the first note of the tracks it transforms, and moves every track by the
same interval; from an estimate it takes the notes in the target's mode, which works for the seven modes and needs
`--key` for the rest. When the new key is major or minor, the key signature in force at that first note becomes the
new key's, and the track's other key signatures move by the same interval — except on a change of mode, which says
nothing about where they go: those are left as they were, and the run says how many. It says too when key signatures
sit on a track it did not transform. With no `--select`, polyphonic aftertouch moves with its notes. With `--map`
naming a bass map, keyswitches never change pitch, in these presets and in every pitch operation, while the other
operations of a pass still move them; a step that would move a played note onto a keyswitch is refused. A drum map
refuses these presets.

`follow=CHART` moves each selected note from the chord it was played over to CHART's chord at the same place, by
its place in that chord: the chord's bass note to the new bass note, its own third, fifth and seventh to the new
chord's, and any other note keeps its distance above the root, in the octave nearest the note moved the shorter
way; over a chord with no third, such as a power chord, a minor or major third takes the new chord's. That reads a
slash chord as a bassline does: with `--upper` the notes are an upper part, so a slash chord reads as its chord and
its bass note is left to the bass, and `--chords` is needed. The chords the notes were played over are `--chords`,
a chart as `groovebin roots` prints it, else the ones `roots` reads from the transformed tracks' notes — a reading
made for basslines, so give `--chords` for any other part; a `chords` line at the head of the run says which.
Both charts are laid from bar 1 and repeat when shorter; a bar with more chords than ticks is refused. A note a
32nd note or less before a chord change on either chart counts as on the change, since a played downbeat often
comes early.

Nothing is added, dropped or shortened: the run counts the notes that took the chord of a change they lead into,
the notes held into a chord they are not in, and the notes that landed on a pitch another note of their start and
channel already had. With no `--select`, polyphonic aftertouch moves with its note. A bass map's keyswitches never
move, and a note the move takes out of the map's range goes an octave the other way, counted too. A drum map
refuses `follow`, and so does a `follow` after a step that moves positions or pitches — an operation on either, a
theory preset, `humanize`, `swing`, a reverse, `half-speed` or `double-speed` — since it reads each note where and
as it was played; a preset after `follow` that reads the notes' key needs `--key`. A second `follow` reads the
first one's chart. A note pushed outside 0–127 is refused.

Measured on the 1,256 grooves EZbass installs, each followed from the chords it is labelled with onto another
groove's of the same meter and length (505 pairs): the bass holds the root, third and fifth for about the same
share of the time over the new chart as over its own (67.0%, 5.0% and 11.4%, against 67.0%, 4.8% and 11.4%); of
the new charts' 2,113 changes, 85.2% have the new chord's bass note on them, against 93.0% over their own charts,
since the line keeps its rhythm and a change the old chart did not have can fall between its notes; and following
back returns 98.8% of the notes to their pitch. A groove followed onto its own chart comes back unchanged.

| Flag | |
|---|---|
| `-o`, `--out FILE` | the file to write (required); never the input |
| `--track N` | transform only track N, counting from 1; repeat for more tracks |
| `--select COND[,COND…]` | which notes (default every note) |
| `--op OP:FIELD[=VALUE]` | an operation; repeat for more |
| `--preset NAME[=VALUE]` | a preset; repeat for more |
| `--presets` | list the presets and exit; takes no file, flag or operation |
| `--seed N\|random` | the seed for `random` and `humanize`; 0 by default so a run repeats, `random` prints the one it chose |
| `--key KEY` | the key the notes are in, for `scale-quantize`, `diatonic` and `change-key` |
| `--chords CHART` | the chords the notes were played over, for `follow` (default: read from the notes) |
| `--upper` | for `follow`: the notes are an upper part, not the bass, so a slash chord reads as its chord |
| `--map MAP` | the note map the notes follow: a bass map's keyswitches never change pitch |
| `--force` | replace an existing `--out` file |

### groovebin feel

    groovebin feel programmed.mid --from played.mid --map gm -o felt.mid
    groovebin feel verse.mid --from 3f2a9c --map addictive-drums-2 --timing 70 -o verse-felt.mid

Lays another part's feel on this file's notes, as a groove template. The reference — a `.mid` file, or a
pattern from the index by its id — gives, at each eighth or sixteenth of the bar, how far its notes sit from
that grid line and how hard they strike against their voice's average. With `--map`, the voices are the
kick, the snare (sidestick included), the hands (the hi-hat but not its pedal, and the ride) and the rest,
each with its own feel, and a position a voice never plays in the reference takes every voice's feel there.
Without `--map`, one feel covers every note. A reference pattern is read through its own map.

A note within a third of a grid step of a grid line the reference plays moves `--timing` percent of the way
to the reference's offset there, and its velocity `--velocity` percent of the way to the reference's
accent, scaled to the average of the note's own voice so a soft part keeps its level. Any other note — a
sixteenth under an eighth-note template, a note in a bar of another length — is left as it was and
counted, and a note that would move before the file's start is held there. Where one voice of the reference
strikes near the same grid line twice in a bar, only the nearer stroke counts, so a ghost note does not
pull the backbeat. The grid is the reference's own: sixteenths when its hands play sixteenths, else eighths,
since a triplet shuffle's off-beat sits nearer the next sixteenth than the "and". Without `--map` there
are no hands to read and the grid is sixteenths, so name `--grid 8` for a shuffle. Every other event comes
back as it was. It says how many of this file's time signatures were skipped, as `groovebin notes` does, and
how many of a reference file's, on a line that leads with its path as given. A `--from` ending in `.mid`, or
holding a `/`, that is not a file is refused as a missing file.

| Flag | |
|---|---|
| `--from FILE\|ID` | the reference: a `.mid` file, or a pattern id from the index (required) |
| `-o`, `--out FILE` | the file to write (required) |
| `--map MAP` | the drum map the notes follow; a reference file follows it too |
| `--grid 8\|16` | the template's grid (default: the reference's own) |
| `--timing PCT` | how far each note moves toward the reference, 0–100 (default 100) |
| `--velocity PCT` | how far each velocity moves toward the reference's accent, 0–100 (default 100) |
| `--track N` | change only this track; repeat for more |
| `--force` | replace an existing `--out` file |
| `--db FILE` | the index file, for a pattern id |

### groovebin anchors

    groovebin anchors groove.mid --map addictive-drums-2
    groovebin anchors groove.mid --map gm --bars 4 --json

Prints where a drum file's kick, snare and hands strike, a line per bar on a sixteenth grid — the lanes
`search` ranks by and `bass` follows — then the whole file's lanes on one last line, which `search --rhythm`
reads as it is. The snare lane holds the sidestick; the hands are the hi-hat, less its pedal, and the ride. A
note rounding onto a bar line starts the next bar, the last note's included. A bar whose meter holds no whole
number of sixteenths prints empty and says so, and the last line then says there are no lanes to search with,
as it does for a file with no kick, snare or hands note. Fills are not marked: telling one from notes alone
reads too many tom grooves and phrase ends as fills to be worth printing. Without `--json`, it says how many
time signatures were skipped, as `groovebin notes` does.

| Flag | |
|---|---|
| `--map MAP` | the drum map the notes follow (required) |
| `--bars N` | the first N bars, at most through the bar the last note lands in (default: through that bar) |
| `--track N` | read only track N, counting from 1; repeat for more tracks |
| `--json` | a record per bar: its number, its steps and a lane per voice |

### groovebin roots

    groovebin roots bassline.mid
    groovebin roots ezbass-line.mid --map ezbass --track 2 --json
    groovebin roots bassline.mid -o roots.mid

Prints the chords a bassline implies, one chart cell a bar: `| Am | F G | E5 |`. A bar's root is the pitch
class held longest in it, the note on the bar counting three times; a bar splits into two chords when each
half has a root of its own that holds 80% of it. A chord is major or minor when the bass holds its third
for at least 5% of it, and otherwise a power chord (`A5`), since a bassline seldom says which. A bar with
no notes keeps the chord before it. Without `--json`, it says how many time signatures were skipped, as
`groovebin notes` does.

Measured beat by beat on the 9,018 chords EZbass labels the 1,256 grooves it installs with, the root read
matches the label's bass note on 89.8% of beats (the label's root on 87.8%, the gap being slash chords).
Where the label's bass note changes on a beat, the root read changes there too 87.8% of the time, and 77.6%
of the changes it reads are the label's. A major or minor call, made on 17.4% of the beats read right (the
rest print as power chords), is right 88.7% of the time. The chart is the syntax `groovebin` reads chords in.

A `scale` line follows: the major scale and its relative minor whose notes the line holds, found by
Krumhansl and Kessler's key profiles against each pitch class's held length. It names the pair because a
bassline seldom says which of the two is home: across the same grooves, 97.5% of the chords they were
played over have their root in the scale found, while the tonic itself matches the first chord's root only
about two times in three.

With `-o` it also writes a file of the chart's roots: a note per chord at its slash bass, else its root, in
`--octave` (default 2, notes 36–47), velocity 100 on channel 1, as long as the chord, after a first track
holding the source's tempo, meter and key signatures. With `--map`, an `--octave` that puts a root on one of
the map's keyswitches is refused. `bass --roots-from` reads it back as the same roots; a third or a slash comes
back as a power chord on that root, since a line of roots holds no third.

| Flag | |
|---|---|
| `--map MAP` | the bass map the notes follow; its keyswitches are left out |
| `--track N` | read only this track; repeat for more |
| `--json` | each chord with its start and end ticks and its bar |
| `-o`, `--out FILE` | also write the roots as a MIDI file |
| `--octave N` | the octave of the `-o` file's notes, C4 being 60 |
| `--force` | replace an existing `--out` file |

### groovebin analyze

    groovebin analyze bassline.mid
    groovebin analyze bassline.mid --drums drums.mid --drum-map addictive-drums-2 --chords "| Am | F G |"
    groovebin analyze song.mid --track 2 --drums song.mid --drum-track 1 --drum-map gm

Says what a bassline does. On its own: onsets a bar, the share on a beat of its meter (a dotted quarter in
6/8, 9/8 and 12/8), and its lowest and highest notes. With `--drums`, on the same timeline and rescaled to
the bassline's PPQ: the share of bass onsets on a kick, of kicks with a bass onset, and of snares with one.
A `scale` line names the scale the line holds, as `groovebin roots` finds it. With `--chords`, a chart that
repeats when it is shorter than the line: the share of chord changes with the new chord's bass note on
them, and how long the bass holds the chord's own root, third, fifth and seventh, and other notes — B is
not a seventh over C7, whose seventh is B flat. A bar of the chart with more chords than ticks is refused.
An onset within a 32nd note of another counts as with it, and only the bassline's own bars count: drums
that run past it are left out. With `--map ezbass`, keyswitches are counted by what they do instead of
being read as notes. Without `--json`, it says how many of the bassline's time signatures were skipped, as
`groovebin notes` does.

| Flag | |
|---|---|
| `--map MAP` | the bass map the notes follow |
| `--track N` | read only this track; repeat for more |
| `--drums FILE` | a MIDI file holding the drums |
| `--drum-map MAP` | the drum map the `--drums` notes follow; needed with `--drums` |
| `--drum-track N` | read only this track of `--drums`; repeat for more |
| `--chords CHART` | the chords under the line, as `groovebin roots` prints them |
| `--json` | the report as JSON |

### groovebin bass

    groovebin bass --drums verse.mid --drum-map addictive-drums-2 --chords "| Am | F G | C | E |" -o bass.mid
    groovebin bass --drums verse.mid --drum-map gm --roots-from ezbass-line.mid --map ezbass --mute -o bass.mid
    groovebin bass --drums verse.mid --drum-map gm --chords "| A5 | D5 E5 |" --on kick,snare --root-only --push --approach 0 -o bass.mid
    groovebin bass --drums song.mid --drum-map addictive-drums-2 --chords "| E5 | C5 D5 |" --follow-toms large -o bass.mid

Writes a bassline over a drum file's kicks and a chord chart, by rules measured on EZbass's grooves and
the chords they are labelled with:

- a note on every kick, at the kick's velocity; strokes that land almost together, within about a 32nd note of
  each other or of a change, can share one note, at the velocity of one of them
- the chord's bass note on the first beat and on every change, with or without a kick there: those grooves
  put it on 94% of changes
- a chord tone between changes, drawn in about the proportions they play them: root 54, fifth 13, third 7,
  seventh 6.5 (a tone the chord lacks becomes the root)
- with `--approach` percent likelihood (default 58.8, about the share of their changes led into this way), an approach
  note one or two sixteenths before a change with no other note starting in the two sixteenths before it. Its
  interval from the new bass note is drawn in about the proportions they play them: a half step below 13.1, a whole step
  above 11.4, a half step above 11.3, a whole step below 8, the fifth 15. The fifth goes a fourth below or a fifth
  above the new bass note, whichever is nearer the note before the approach, and when both are as near, the lower
  of those inside `--low` to `--high`. An approach that would fall outside `--low` to `--high`, or within a 32nd
  note after the start of the note before it, is left out
- every note but an approach note in the octave nearest the note before it (an approach note does not count as
  that note), inside `--low` to `--high`, and held until the next note, a rest or the end of the last chord, two
  quarter notes at most

These rules, and what the options below say of the line, leave out the runs of `--follow-toms`: a run and the note it
lands on have rules of their own, given with that option.

A change, in these rules, is a new bass note: `Am` to `Am7` is none, `C` to `C/E` is one. A sixteenth is a quarter
of the drum file's ticks per quarter note, an eighth half of them and a 32nd an eighth of them, each rounded down. The
rules refuse chords that start a 32nd note or less apart, the same chord repeated included. That refusal names the
bar where the first of two such chords starts. The rules refuse a drum file with fewer than 8 ticks a quarter note,
and a chart bar with more chords and rests than ticks.

Three options change those rules, for a line that plays its roots with the kick and the snare:

- `--on kick,snare` gives the snare strokes notes as well, at the snare's velocity; strokes almost together can
  share one, as above
- `--root-only` draws no chord tones: where the rules would draw one by rate, the note is its chord's bass note
  (`--push` still moves it, as below)
- `--push` gives a note in the last eighth before a change, or up to a 32nd note ahead of that eighth, the new
  bass note. A note is pushed once, onto the first change after it; never across a rest, and never a note that
  is itself on a change. It changes pitches and adds no note of its own; the rules' own note on a change (the
  one they add when no stroke's note lands there) is left out once that change has been pushed

A `-` or `N.C.` in the chart, written exactly so, is a rest: it takes a chord's share of its bar (`| A5 - |` is
half a bar of A5 and half a bar of rest), and no note starts or rings in it, whatever the drums play there. The
rules let no note ring past the last chord either. The chord after a rest gets no note of its own: the first
note in it, or, if it has none, in the chords straight after it that keep its bass note, is that bass note and is
never pushed. A kick, or a snare with `--on kick,snare`, in a rest a 32nd note or less before the chord after it
can give that chord its bass note, at that chord's start. A note that a stroke in the chords would put within a
32nd note of any of these is played there instead: the first chord's start, a change, and where the chords come
back after a rest. A chart that leaves the drums' bars with no chord at all is refused. A chart under which the
line would have no note, keyswitches aside, is refused too, which can happen only where no kick, or snare with
`--on kick,snare`, falls inside its chords. Only the rules take a rest: with `--library`, and in every other
command's chart, one is refused.

With `--push`, `--root-only`, or a rest anywhere in the chart, no approach notes are written: `--approach` is
then 0 unless given, and a rate above 0 is refused.

`--follow-toms` has the bass run down the scale with the drums' tom fills: with every one of them, with
`--follow-toms large` only those a whole bar long, or with `--follow-toms 2` every second one, `3` every third and so
on. A bar has a tom fill where two tom strokes or more come after its last hi-hat, ride or cymbal stroke, from the next
beat on, and the next bar does not have one too. The hi-hat's pedal is no such stroke, strokes under 30 milliseconds
apart count as one, and a stroke up to a 32nd note ahead of a beat or a bar line counts on it. Where the last of them is
a stroke of a ride's bell, from the bar's second beat on, and there is no other in its beat or the beat before, it is
part of the fill. The line is written first, as without the option, and then:

- From the fill's first tom to the end of its bar, the line gives way to a run: a note on each tom and kick stroke, and
  with `--on kick,snare` each snare stroke, 14 softer than the stroke and within 88 to 112.
- The run goes down the scale by step onto the bass note of the next bar's chord. That is the line's own note where it
  has one within a 32nd note of the downbeat, else one added there. Where the chart's bass note changes in the run, the
  run's next note, or one up to a 32nd note ahead of the change, is the new bass note, and the run goes on from it toward
  the next one, upward where the next is higher.
- A run stays inside `--low` to `--high`, or to G3 where `--high` is not given (G4 with `--map ezbass`). Where the note it
  lands on leaves fewer steps under the top than the run has notes, that note goes down by octaves, as far as `--low`
  allows, until there are enough. Where there are still too few, notes repeat.
- The scale is `--key`, read as `groovebin transform` reads a key: `E minor`, and a bare `E` is E major. Without it the
  scale is the one on the root of the chart's first chord: minor, unless the major scale holds more of the chart's
  notes, each counted for as long as its chord lasts.
- Where two notes of the run would be under 75 milliseconds apart at the drum file's tempo, as in a quick fill, the run
  plays only the strokes within a 32nd note of one of the bar's eighth notes.
- The line stays as it was in a fill where that leaves fewer than two strokes, or two still under 75 milliseconds apart,
  and in one where the chart has a rest in the fill or on the downbeat after it. Such a fill still counts for `2` and
  `3`.
- No note of a run starts in a rest: a stroke in one just ahead of the fill is played at the start of the chord after it.
- In the drums' last bar the run heads for the chord the chart gives next, or for the last chord with `--roots-from`,
  and no note is added after it.

The report gives the scale, how many tom fills the drums have, the bars it followed and each one it left alone with the
reason. A run's notes are in its count of notes, but not in its counts of notes on kicks and on snares, approach notes,
pushes and mutes. Over a song `groovebin arrange` wrote, `--follow-toms large` finds the large fills it laid in, but for
one with a tom fill in the next bar too.

`--library` picks real bars from a bass library instead of the rules: an index built with a bass map and
the chord files beside its grooves (`groovebin index <folder> --map ezbass`). Each drum bar takes the
library bar whose onsets best meet its kicks — as `search --like` measures it — or the bar that followed the
last pick in its own groove when that is within a step of the best, so a groove's phrase carries on. Each
note is re-voiced from the chord it was played over onto the chart's chord at its new place: the bass note
to the new bass note, a third, fifth or seventh to the new chord's own, anything else with the root, the
line's contour kept and folded into the register. A note played just before a bar line, a downbeat pushed
early, belongs to the bar it anticipates, and where two picks come from different grooves the first one's
notes end by the next one's first note, so nothing is struck twice or rings over. Keyswitches and
controllers come as they were, a poly-aftertouch key following the note it touches, and each bar starts
under the vibrato (CC 1), sustain (CC 64), damping (CC 67) and pitch bend its source played it with, reset
to rest where its source had set none, so a pedal one groove held does not stay down in the next. `--role`
and `--tempo` narrow the bars it picks from, and the report names each bar's source.

`--roots-from` takes the chords from another bassline instead, as `groovebin roots` reads them, and prints the chart
it used; a file that gives no chord over the drum file's bars, such as one with no note in them other than the
keyswitches of the map `--map` names, is refused. With `--map ezbass` the file is read in EZbass's keys too, so move a
bassline for another instrument up an octave first ([Note maps](#note-maps)).

With `--map ezbass`, or a `--library` whose patterns follow it, the register not given is an octave up, E2 to D4: the
keys below A1 are EZbass's keyswitches, and it sounds every key an octave lower than other instruments do. Another bass
sound plays that line an octave high: for one, leave `--map` out, or move a `--library` line down with `groovebin transform
--op add:pitch=-12` and no `--map`. Of `--low` and `--high`, one given alone leaves the other at its default.

With `--map ezbass`, `--mute` puts EZbass's loud-mute keyswitch on each snare the bass leaves open: one inside the
chords with no note of the line, keyswitches aside, starting within a 32nd note of it. EZbass plays a short thud there and
stops a note still ringing. `--mute` is refused with `--on kick,snare`. The `--mute`
keyswitches are not notes in these rules: none is the note before another or the next note, and each ends by the
next keyswitch, the next rest or the end of the last chord. The file holds the drum file's tempo and meter on a
first track and the line on a second, at its PPQ. The report counts the notes on kicks, the chord changes, the
approach notes and the mutes, and the notes on snares and the pushes when those are asked for; a note that was
already on the new bass note, in any octave, is not counted as a push. It says how many of the drum file's time
signatures were skipped, as `groovebin notes` does. The same seed and files give the same line.

| Flag | |
|---|---|
| `--drums FILE` | the MIDI file holding the drums (required) |
| `--drum-map MAP` | the drum map the drums follow (required) |
| `--drum-track N` | read only this track of `--drums`; repeat for more |
| `--chords CHART` | the chords, a chart that repeats when shorter than the drums; `-` or `N.C.` is a rest |
| `--roots-from FILE` | take the chords from a bassline instead |
| `-o`, `--out FILE` | the file to write (required) |
| `--map MAP` | the bass map to write in, and to read `--roots-from`'s keyswitches with |
| `--mute` | the map's loud-mute keyswitch on each snare inside the chords with no note of the line, keyswitches aside, starting within a 32nd note of it; not with `--library` or `--on kick,snare` |
| `--approach PCT` | how often a change gets an approach note, 0–100 (default 58.8; 0 with `--push`, `--root-only` or a rest in the chart, where more is refused); not with `--library` |
| `--on kick\|kick,snare` | the drum strokes that get a note (default `kick`); not with `--library` |
| `--root-only` | the chord's bass note in place of the chord tones drawn by rate; not with `--library` |
| `--push` | a note in the last eighth before a change of bass note plays the new bass note; not with `--library` |
| `--follow-toms [large\|N]` | run down the scale with the drums' tom fills: every one, only those a whole bar long, or every Nth; not with `--library` |
| `--key KEY` | the scale `--follow-toms` runs down (default the key of the chart's first chord) |
| `--library DB` | pick real bars from a bass library index instead of the rules |
| `--role ROLE` | with `--library`, only patterns of this role |
| `--tempo RANGE` | with `--library`, only patterns in this tempo range, as `groovebin search` takes it |
| `--low NOTE`, `--high NOTE` | the register, 12 notes or more, as note names with C4 = 60 (default E1 to D3, and E1 to G3 in a run of `--follow-toms`; an octave up in EZbass's map); with a bass map it starts above the map's keyswitches |
| `--seed N` | 0 or more; without it a new seed is chosen and printed |
| `--force` | replace an existing `--out` file |

### groovebin index

    groovebin index ~/Grooves --map addictive-drums-2
    groovebin index --csv MidiDb.csv --map addictive-drums-2

Builds the pattern library index from every `.mid` file under a folder, or from a `MidiDb.csv` (which
carries each pattern's file). The index is replaced whole only when the build succeeds; a file that
cannot be read or does not parse, or a subfolder that cannot be listed, is kept as a row that says why
and is left out of searches. The report names the first five such rows by file name, each with why; past five,
the line after them gives, after its first colon, the command that lists every one: `search --failed`, with `--db`
where the index was given one. A path in it that holds a character that does not print is shown in quotes as `repr`
writes it, which a shell does not read: retype it. A pattern with no notes is indexed, counted in the report and left
out of searches. A folder that cannot be listed at all fails the build. A folder with no `.mid` or `.midi` file under
it, and no subfolder that cannot be listed, is refused, and an index already there is left as it was. An index path
that goes through a file is refused, naming the file.

A folder's patterns are labelled from their paths:

- a name `<group>_V_<variant>_C_<category>` gives group, variant and category, and a trailing `_F_`
  marks a fill; otherwise the parent folder is the group, the file name the variant and the first
  folder the category
- a fill is that flag, or the word "fill" or "fills" in the variant or its folder
- the role is the first section word — intro, verse, pre-chorus, chorus, bridge, outro (or ending) —
  in the variant, else in the nearest folder that has one
- the fill and section words and `bpm` may be joined to the name by `_` or digits (`Fill_01`,
  `Verse2`, `120bpm_Funk`), never by letters (`Refill`, `Choruses`)
- meter and tempo come from the file; a meter (`6-8`, `3:4`) or tempo (`92bpm`) in the path is used
  only when the file has none, and a file with neither is in 4/4, the file format's default. A number
  pair with a numerator of 1 (`1-8`) is not read as a meter

With `--map`, the index also records each pattern's feel, read through the map: which sixteenths the kick, the
snare (sidestick included) and the hands (the hi-hat but not its pedal, and the ride) strike in each bar, and
the numbers `search` filters on and `show` prints — density, syncopation, subdivision, eighth and sixteenth
swing, how far behind the beat the snare sits, and how much harder the hands strike on the beat than off it,
with each voice's accent profile. A library indexed without a map has none of these. Every pattern keeps its
channel events — controllers, aftertouch, pitch bend, program changes — beside its notes. An index in a layout
this version does not read, such as one written before 0.5.0, is refused with the `groovebin index` command that
builds it again, which ends the message and starts after the first colon that follows the words "this command". It
holds the folder or CSV the index was built from, else `FOLDER` or `CSV` in its place; the `--map` it was built
with, else `--map` where its patterns share a map; and its `--db`. An index written by 0.12.0 or later keeps its
folder or CSV and its map. A path or map name in the command that holds a
character that does not print is shown in quotes as `repr` writes it, which a shell does not read: retype it.

A folder index also reads the chord file EZbass keeps beside each of its grooves (`.midchordinfo`), from
the folder you pass and nowhere else: the chords the groove was played over, how often they change a bar,
and whether the first is major or minor. Both the chord file's layouts are read. The report counts the
grooves with chords and any chord file it could not read.

| Flag | |
|---|---|
| `--csv FILE` | read a `MidiDb.csv` instead of a folder; its columns label each pattern |
| `--map MAP` | the note map the patterns follow, stored with each: a drum map records each pattern's feel, a bass map (`ezbass`) makes a library `bass --library` picks from; leave out for any other library |
| `--db FILE` | the index file (default `$XDG_CACHE_HOME/groovebin/library.sqlite`, or under `~/.cache`) |

### groovebin search

    groovebin search --role verse --meter 4/4 --tempo 90-110
    groovebin search --subdivision 16ths --swing16 0.6-0.7 --lag ">5"
    groovebin search --like 3f2a9c --beat
    groovebin search --like my-groove.mid --like-map gm --category Funk
    groovebin search --rhythm "kick=x.....x.x....... snare=....x.......x..."

Lists the patterns matching every filter given, with id, meter, tempo, beat or fill, bars, role,
category, group and variant. `--json` adds every feel column. A pattern with no notes is never listed.

`--failed` lists the patterns that did not parse instead, by file name: each one's id, file and why, as
`show` prints it, and with `--json` its labels too. It lists every one unless `--limit` is given, and
takes no filter, `--like` or `--rhythm`.

The feel filters read what the index recorded with `--map`:

- **density**: kick, snare and hand onsets a bar, each voice counted once per sixteenth
- **syncopation**: a bar's kick and snare together, the bar heard as a loop (Longuet-Higgins and Lee):
  each onset followed by silence over a stronger beat position adds how much stronger it is; 0 when
  every silence falls on a weaker position than the note before it
- **subdivision**: what the hands play against the quarter note — `quarters`, `8ths`, `16ths`, or
  `triplets` when their off-beat strokes sit nearer a triplet grid
- **swing8**: where the off-beat eighth sits in its beat, 0.5 straight and 0.667 a triplet shuffle, over
  beats that hold a hand stroke on the beat and exactly one between 0.4 and 0.72 of it; at least four
  such beats, and only in meters whose beat is a quarter note
- **swing16**: where the off-beat sixteenth sits in its eighth, read the same way
- **lag**: how far behind the beat the snare strikes, in ticks at 960 PPQ, over strokes within an eighth
  of a beat of one; below 0 is ahead of it
- **accent**: the hands' mean velocity on the beats less their mean off them, in velocity units — above 0 the
  beat is accented, below 0 the off-beat is pushed. Off a beat is 0.4 to 0.72 of the way through it, the window
  swing8 reads, so a shuffle's swung eighth counts; a compound meter's beat is its dotted quarter and its
  off-beats the eighths between, and in 5/8 or 7/8 the beat is the eighth. For scale: on Logic Pro 13.0's
  Drummer, one eight-bar region from each of its 20 acoustic styles at its default preset (4/4, 120 bpm, the
  `drum-kit-designer` map), 15 regions have an accent — half of them between 14 and 36, the median 32, three
  below 0 — and five have none: the hands stay on the beats in three and play neither hi-hat nor ride in two

`--swing` is the source's own label, a `MidiDb.csv`'s Swing column. Measured against the notes of
Addictive Drums 2's grooves, its values below 0.5 go with swung eighths and those above 0.5 with
swung sixteenths; `--swing8` and `--swing16` read either from the notes of any library.

`--like` ranks by rhythm instead, nearest first, with the distance leading each row. For each of the
query's distinct bars that strike anything (the first 16), the nearest bar of the same length in a
pattern counts: each onset one bar has and the other lacks costs 1, or 0.5 for the hands, and half that
when it pairs with an unmatched onset of the other a sixteenth away, each onset pairing once. The
distance is that cost averaged over the query's bars. A pattern with no bar the length of a query bar is
left out, as is the query pattern itself; every other filter still applies. A `--like` ending in `.mid`,
or holding a `/`, that is not a file is refused as a missing file rather than read as an id. Without
`--json`, a line after the rows says how many of a `--like` file's time signatures were skipped, as
`groovebin notes` does, leading with its path as given.

`--rhythm` ranks the same way against a rhythm typed as lanes: `kick=`, `snare=` or `hands=`, then a
character per sixteenth, `x` for a stroke and `.` for none, and `|` between bars. Only the lanes given
count, so `--rhythm "kick=x.....x.x......."` finds that kick under any snare and hands. A lane of one bar
plays in every bar; lanes of several bars give the same number of them, and each bar has as many steps in
every lane — 16 for 4/4, 12 for 3/4. `show ID --rhythm` prints a pattern's lanes in this form, to edit and
search with.

| Flag | |
|---|---|
| `--category TEXT` | whole value, any case |
| `--role ROLE` | intro, verse, pre-chorus, chorus, bridge or outro |
| `--meter N/D` | e.g. `4/4` |
| `--tempo RANGE` | `100-130`, `<90`, `>=140` or `98`; bounds match to the digits written |
| `--fill` | fills only |
| `--beat` | beats only |
| `--swing RANGE` | the source's own swing label, as `--tempo` |
| `--intensity RANGE` | as `--tempo` |
| `--group TEXT` | a substring of the group |
| `--variant TEXT` | a substring of the variant |
| `--library NAME` | whole value, any case |
| `--subdivision KIND` | `quarters`, `8ths`, `16ths` or `triplets` |
| `--density RANGE` | as `--tempo` |
| `--syncopation RANGE` | as `--tempo` |
| `--swing8 RANGE` | as `--tempo` |
| `--swing16 RANGE` | as `--tempo` |
| `--lag RANGE` | as `--tempo`; a bound may be negative: `<-10`, and with `=` for a range that starts with one: `--lag=-20--5` |
| `--accent RANGE` | as `--tempo`; a bound may be negative, as `--lag` |
| `--quality major\|minor` | the first chord a groove was played over, from its chord file |
| `--changes RANGE` | chord changes a bar, 0 for one chord throughout, as `--tempo` |
| `--like ID\|FILE` | rank by rhythm against a pattern's id or a `.mid` file |
| `--like-map MAP` | the drum map a `--like` file's notes follow; needed for a file, refused for an id |
| `--rhythm LANES` | rank by rhythm against typed lanes; only the lanes given count |
| `--failed` | the patterns that did not parse, by file name, with why |
| `--limit N` | at most N rows (default 50, every one with `--failed`; 0 for all) |
| `--json` | the rows as JSON |
| `--db FILE` | the index file |

### groovebin show

    groovebin show 3f2a9c

Draws one pattern, a cell per sixteenth and `|` at each bar: a lane per note number named by its drum map, or,
for a pattern with no drum map, a piano roll with note names and held notes (`=`). `X` is velocity 100 and up,
`x` 64–99, `o` below. A pattern indexed with a map has a `feel` line first: its density, syncopation,
subdivision, swing8, swing16, lag and accent, named as `search` filters them, `-` where there was nothing to
measure. Then an `accent` line per voice: each sixteenth's mean velocity over the voice's own mean, in percent,
`.` where it never strikes, for its bar length with the most struck steps. A pattern with a chord file has a
`chords` line: each chord and the bar it starts in.

With `--rhythm`, it prints only the pattern's kick, snare and hands as the lanes `search --rhythm` reads,
all on one line. A pattern with a bar that holds no whole number of sixteenths has no lanes to
print, and says so.

| Flag | |
|---|---|
| `--map MAP` | name each lane from this map instead of the pattern's own |
| `--rhythm` | print its kick, snare and hands as `search --rhythm` lanes |
| `--db FILE` | the index file |

### groovebin generate

    groovebin generate --meter 4/4 --bars 16 --fills --role verse -o verse.mid
    groovebin generate --meter 4/4 --bars 16 --role verse -o verse.mid \
        --rhythm "kick=..x.....x.......|x.......x.x...x. snare=....x.......x..."
    groovebin generate --follow ezbass-line.mid --follow-map ezbass --role verse --fills -o verse.mid
    groovebin generate --follow "x-x-x-x-x-x-....|x---....x-x-x-x-" --meter 4/4 --bars 8 -o verse.mid
    groovebin generate --follow ezbass-line.mid --follow-map ezbass --follow-kick --role verse -o verse.mid
    groovebin generate --follow ezbass-line.mid --follow-map ezbass --follow-kick --follow-hands --role chorus -o chorus.mid

Writes a drum phrase picked bar by bar from the library: a picker over real bars, not a model. With `--rhythm` and
with `--follow-kick`, a kick and a snare are then played over those bars. The first bar starts a pattern; each next
bar has the kick and snare onsets (the notes each pattern's drum map calls kick and snare, on a sixteenth grid)
nearest those of the bar that followed the last pick in its own pattern. With `--fills`, every fourth bar is the fill
bar nearest the groove bar it replaces; a fill whose last bar is only a landing gives the bar before it. Timing moves
up to 5 ticks and velocity up to 6 (a soft kick under `--follow-kick` and a soft snare under `--follow-hands` by
more), and each note ends by the next note of its pitch, so a reader pairs every note-off with its own note. The file
holds the first pick's tempo, or a `--follow` file's own, and the meter, at 960 PPQ.

`--rhythm` picks the bars another way: to a kick and a snare you type, as lanes the way `search --rhythm` reads them —
a step per sixteenth, `|` between bars, each bar the meter's length, a lane of one bar playing in every bar, and the
typed bars repeating to `--bars`. A bar is off by one step for each sixteenth where its kick, or its snare, differs
from the lane typed; only the lanes given count, and a hands lane is refused. A groove bar that holds a tom is never
picked; where every bar left holds one, the phrase is refused. The phrase is the sequence of bars with the fewest
steps off, where a change of pattern — any bar that is not the bar after the last pick in its own pattern — counts as
one step, so one pattern plays in its own order for as long as it fits; among equal sequences a pattern starts on its
first bar, and the seed decides the rest.

Then every groove bar plays each lane typed exactly, but for a stroke a fill plays onto its downbeat: the strokes of
that drum on the lane's sixteenths stay as they are, a sixteenth of the lane no stroke of the drum is on gets one, and
the drum's other strokes in the bar are left out. With a snare lane the groove bars' sidesticks are left out too, so
the typed snare is always a snare. A stroke counts on the sixteenth nearest its start, so one played just ahead of a
bar line counts on the downbeat after it, and one just ahead of the phrase's end on the downbeat of the typed rhythm's
next bar, where nothing is added. A stroke added takes its drum's commonest note among the bar's strokes of that drum,
left out or not, at their median velocity, counting only those at velocity 64 or more where there are any; a bar with
no stroke of that drum takes the phrase's, and a phrase with none the map's `kick` or `snare` at velocity 100. A lane
not typed plays as the bar does, and so do the hands and every other drum. With `--fills`, every fourth bar is still the fill
nearest the groove bar it replaces. A fill plays as it is, and so does a stroke played onto its downbeat; a stroke a
fill plays onto the next downbeat stays too, typed or not. The listing adds the strokes added and left out, and the
changes of pattern.

`--follow` picks beats to go with a riff: a bass or guitar part's rhythm, from a `.mid` file or typed as one lane.
In a lane each character is a sixteenth: `x` a note starting, `-` a note still sounding, `.` silence, with `|`
between bars, each bar the meter's length. In a file a note starts on the sixteenth nearest its start. Text that
names no file is a lane, and is refused as naming no file where it ends in `.mid` or `.midi`, holds a `/`, or holds a
character a lane does not.

A picked groove bar plays at most 13.1 strokes a second, at most 5.4 of them timekeeping (the hi-hat but not its
pedal, the ride and the cymbals), and has a kick, a snare or sidestick on a beat after the first, two timekeeping
strokes or more and no tom. A pattern is picked only if every bar of it is a beat. A phrase enters a pattern at its
first bar and plays its bars in order, the last followed by the first.

- A beat of the bar is the meter's own: a quarter note in 4/4 and 3/4, a dotted quarter in 6/8 and 12/8.
- In 2/4 the snare or sidestick may fall on any eighth after the first, and the hi-hat's pedal is a timekeeping
  stroke too.
- Every note of a bar is one of its strokes, the hi-hat's pedal, ghost notes and percussion included, and one played
  just ahead of the next bar line is a stroke of the bar that holds it.
- The strokes a second are read at the riff file's fastest tempo up to the phrase's end, so a slower passage gets
  beats that would also pass at the fastest. A typed lane, or a file with no tempo, has none: each pattern is then
  read at its own tagged tempo, a pattern with no tag passes both limits, and a later pattern can play faster than
  its own tempo. `--tempo` holds the pool to the tempos given.

`--follow` picks by misses unless `--follow-kick` is given without `--follow-hands`. A miss is a sixteenth with a kick
or a snare where no riff note starts, or a riff note that starts with neither; a bar where no riff note starts has
none. A kick or a snare counts on the sixteenth nearest its start, so one played just ahead of a bar line counts in
the bar after it, not its own; a sidestick counts as a snare.

The phrase is then the sequence of beats with the fewest misses, a change of pattern counting as 3. A change of
pattern is any bar that is not the bar after the pick before it in its own pattern, as `--rhythm` counts one, so
starting a pattern again before its last bar is one. Of equal sequences it is the one whose bars' tagged tempos are
nearest the riff's by ratio, half and double it counting as equally far and a bar with no tag as at the riff's tempo,
and then the seed's; a riff with no tempo goes straight to the seed. With `--fills`, every fourth bar is a fill that
plays at most 13.1 strokes a second, a tom allowed: the one that leaves the fewest misses in its bar and the next,
then the one nearest the groove bar it replaces, then the seed's. The groove bars are those picked without `--fills`.
Without `--follow-kick` no bar is edited to fit: the listing gives the misses, the changes of pattern and how many of
the pool's patterns are a beat at the riff's tempo, or at their own. The counts are of the patterns as the library
holds them: the timing each note is then given can write a stroke near midway between two sixteenths on either one.

The beat runs on through the riff's rests (with `--follow-kick`, its hands and the snare do), and a pattern with a tom
in any bar, a floor-tom beat among them, is never picked for a groove bar. A pool with no beat at the tempo it is read
at is refused, and so is `--fills` where no fill plays at most 13.1 strokes a second.

A file's riff runs from bar 1 to the bar its last note starts in, or to the next bar where that start rounds onto the
bar line, and is refused where the meter changes inside it. Every note is the riff's unless `--follow-track` names the
tracks to read, or `--follow-map` the bass map whose keyswitches to leave out. `--meter` may be left out with a file,
whose own is then used, 4/4 where it names none; one that is given must be the file's. The phrase takes the file's
tempo changes up to its end, and no tempo from a file with none. `--bars` may be left out with any riff and is then
the riff's length; a longer one repeats the riff, and a shorter one cuts it. `--follow` and `--rhythm` do not go
together.

`--follow-kick` writes the kick on the notes of a `--follow` file in 4/4, around a snare on beats 2 and 4, over the
hands of one beat or, with `--follow-hands`, of the beats `--follow` alone picks. A typed lane, which holds no pitch
and no velocity, is refused with it, and so is `--fills`; `--follow-hands` is refused without it.

- The riff's notes in one eighth note of a bar are one strum: on the first one's sixteenth, with the lowest one's
  note and the loudest one's velocity.
- The riff asks for a kick on a strum with another note than the strum before it, octaves aside; on one with no strum
  in the eighth before it, such as the first after a hold or a rest; and on one louder than the strum before it and,
  where the eighth after it has a strum, at least as loud as that. It asks for none in the eighth that beat 2 or beat
  4 starts. The strum before a riff's first is its last, and `--bars` repeats or cuts the kicks the whole riff asks
  for.
- Between those go the kicks of a real beat: of the pool's beats with a snare or sidestick on beats 2 and 4 of every bar
  and nowhere else, the one whose kick is nearest the strums. A kick or a strum without the other on its sixteenth
  counts one against a beat; in the eighths beats 2 and 4 start, each of its kicks counts two and a strum nothing.
- A kick of that beat just ahead of a bar line inside the phrase counts on the downbeat after. That beat's kicks are
  left out in the eighths beats 2 and 4 start, and in an eighth with no strum right after an eighth the riff asks for
  a kick in, the phrase's first eighth coming after its last. With no such beat the kick is the riff's alone, and with
  no kick from either it is that of the bars the hands are from.
- Without `--follow-hands`, the hands and every other drum are one pattern's, played from its first bar in order: of
  the pool's beats, the one whose kick and snare, a sidestick not counted, are nearest the riff's kicks and a snare on
  beats 2 and 4.
- With `--follow-hands` they are the ones the same command and seed write without it and without `--follow-kick`, note
  for note, less only the cymbals left out below. So the pattern can change inside the phrase, and a longer `--bars`
  can pick other beats for its first bars. With it, where the loudest snare on a beat 2 or a beat 4 is softer than
  velocity 64, that stroke alone takes the middle velocity, the higher of two, of the phrase's snares at 64 or more;
  with none that loud it stays.
- A crash, a china or a splash of the picked bars (a note whose term starts `cymbal`, so no hi-hat, ride or choke) is
  left out unless it is on beat 2, on beat 4 or on a sixteenth the riff asks for a kick on. Each counts on the
  sixteenth nearest its start once the timing has moved it, and one just ahead of the phrase's end on the downbeat of
  bar 1. A phrase that would strike them on at least twice as many sixteenths as it has bars keeps every one.
- The snare is on beats 2 and 4 of every bar and nowhere else, with no sidestick. It and the kick are played as
  `--rhythm` plays typed lanes.
- No kick is softer than the middle one of the phrase's kicks at velocity 64 or more.

Of beats as near, the one the kick is from, and without `--follow-hands` the one the hands are from, is the one tagged
nearest the riff's tempo by ratio, as above; those hands then go to the seed, and the beat the kick is from is the
same whatever the seed. Neither beat is chosen by a stroke played just ahead of a bar line. The kick is on the
sixteenth nearest its strum, so it can be off the notes of a riff that swings or is played loose, and a bar can play
more than 13.1 strokes a second once its kick is written. The listing gives the phrase's strums and how many tracks
hold the riff's notes, the kicks the riff asks for, those filled in and the beat they are from, the strokes added and
left out for the kick and snare, the cymbals left out where any are, and how many of the pool's patterns are a beat,
in place of the misses and the changes of pattern. In a file that holds more than the riff, name the riff's track with
`--follow-track`: every note read is a strum's. `bass --drums` over the file writes a bass to a kick that came from
the riff.

Bars from different patterns can join awkwardly, and two options, both off unless given, smooth the joins:

- `--crash` works on the bars before timing and velocity are humanised. It puts a crash — the map's `cymbal 1` —
  on the downbeat after each fill, in place of the hands (the hi-hat but not its pedal, and the ride) on that
  downbeat. The downbeat is the bar's first 32nd note: a note that starts in it is on the downbeat. The crash is as
  loud as the loudest note on the downbeat, else the loudest note in the fill bar, a crash it took itself included,
  else velocity 100. A bar with a `cymbal` note (a term starting `cymbal`, which the ride's is not) on its downbeat
  already is left alone, and a fill that ends the phrase gets none.
- `--level` scales each bar's velocities so its kick and snare median matches the first such median in
  the phrase, before the velocity is humanised. The picks and the timing stay as the seed gives them.

With `--rhythm` and with `--follow-kick`, `--level` works on the bars before the kick and snare are played over them,
and so does `--crash` with `--rhythm`. A `--follow-kick` phrase has no fill, so `--crash` adds nothing to it.

The listing names the pool, the seed, every bar's source pattern, and what `--crash` and `--level` did;
the same seed, options and index give the same file. Patterns need a drum map (`groovebin index --map`).

| Flag | |
|---|---|
| `--meter N/D` | the phrase's meter; patterns with any bar in another meter are left out (required, but with a `--follow` file) |
| `--bars N` | the phrase's length, 1–4096 (required, but with `--follow`) |
| `-o`, `--out FILE` | the file to write (required) |
| `--category TEXT` | whole value, any case |
| `--role ROLE` | intro, verse, pre-chorus, chorus, bridge or outro |
| `--tempo RANGE` | as `groovebin search` takes it |
| `--intensity RANGE` | as `groovebin search` takes it |
| `--rhythm LANES` | play this typed kick and snare exactly, over the real bars nearest it, staying on one pattern while it fits |
| `--follow FILE\|LANE` | pick beats whose kick and snare land on this riff's notes: a `.mid` file or a typed lane |
| `--follow-track N` | read only this track of the `--follow` file, from 1 (repeatable) |
| `--follow-map MAP` | the bass map the `--follow` file's notes follow; its keyswitches are not riff notes |
| `--follow-kick` | with a `--follow` file in 4/4, write the kick on the riff's notes, with a snare on 2 and 4, over the hands of one beat unless `--follow-hands` is given |
| `--follow-hands` | with `--follow-kick`, take the hi-hats, cymbals and other drums from the beats `--follow` alone picks |
| `--fills` | every fourth bar from a fill pattern |
| `--crash` | a crash on the downbeat after each fill |
| `--level` | level each bar's velocities to one kick and snare median |
| `--seed N` | 0 or more; without it a new seed is chosen and printed |
| `--map MAP` | write the notes in this drum map; required when the pool mixes maps |
| `--unmapped keep\|drop` | with `--map`, a note with no counterpart keeps its pitch (default) or is dropped |
| `--force` | replace an existing `--out` file |
| `--db FILE` | the index file |

### groovebin arrange

    groovebin arrange 3f9c0a71be --sections "verse 8 | pre-chorus 8 | chorus 8" -o song.mid
    groovebin arrange verse.mid --map addictive-drums-2 --category Metal \
        --sections "verse 8 | pre-chorus 8 opens=4 | chorus 16 crashes=1.5 fills=8:large" -o song.mid

Writes one drum beat as a song's sections, each with its own hi-hat or ride, crashes and fills. Outside the fills the
kick, the snare and the toms stay where the beat plays them. The beat is a `.mid` file, whose notes follow `--map`, or
a pattern id as `groovebin search` prints it.

`--sections` holds the sections in order, with `|` between them. Each is a name (`intro`, `verse`, `pre-chorus`,
`chorus`, `bridge` or `outro`), its length in bars, and any of these settings. What a section leaves out takes the
default of its name:

| Setting | Values | verse | pre-chorus | chorus | intro, bridge, outro |
|---|---|---|---|---|---|
| `hands=` | `closed`, `slight`, `open`, `ride` or `played` | `closed` | `slight` | `ride` | `played` |
| `opens=` | how many bars the hi-hat opens over, at the section's end | 0 | 2 | 0 | 0 |
| `crashes=` | crashes a bar, 0 to 4, or `played` | 0.125 | 0.25 | 0.75 | `played` |
| `crash-velocity=` | 1 to 127 | the kick's or snare's under it, at least 108 | the same | the same | |
| `fills=` | `N:small` or `N:large`, or both kinds with a comma between; `none`; `played` | `4:small,8:large` | the same | the same | `played` |

`played` leaves that part of the section as the beat has it.

**Which bars play.** A beat with as many bars as the sections together, or more, plays straight through, and what is
past the last section is left out. A shorter one starts again at bar 1 of each section and repeats inside it; a last
bar that holds only a hit on its downbeat is then not repeated. A stroke up to a 32nd note ahead of a bar line belongs
to the bar it leads into. A `.mid` file that plays straight through is taken as a finished part: its fills stay in
each section with no `fills=` of its own, and `--volumes` is `played` unless it is given. A pattern takes the
defaults either way.

**Hands.** Each hi-hat stroke, but not the pedal's, and each ride stroke becomes the section's: `closed` a closed hat,
`slight` a slightly open one, `open` a wider one, `ride` the ride. A stroke already on a closed hat stays under
`closed`, and one on a ride under `ride`. No stroke is added or moved. Under `slight` and `open` the pedal is left out
of the section, and under `closed` out of its opening, fills aside, unless no other hi-hat stroke is left there once the
crashes are in. A kit whose map has one open hat plays it for both `slight` and `open`.

**Opening.** Over the section's last `opens` bars the hi-hat goes through the open hats wider than its own in equal
shares, from the least open to the widest, and gets louder. Where the section ends in a fill, the opening ends where
the fill starts and begins that much sooner. It goes with `hands=closed` and `hands=slight`. Where the map has one open
hat, a closed hat opens in one step and a slightly open one only gets louder; `remap` onto such a kit does the same to
a file already written.

**Crashes.** A section gets its rate times its bars, a half rounded up: `crashes=0.25` over 8 bars is 2. They fall on
its downbeats first, bar 1 and the bar after each fill before the others, then on its other beats, and only within 20
milliseconds of a kick or a snare outside its fills, so a section can get fewer than it asks for; the listing gives both
numbers. A crash takes the place of the hi-hat or ride stroke there, on the kit's two crash cymbals by turns. The beat's
own crashes, chinas and splashes outside its fills become strokes of the section's hands: under `hands=played`, of the
hi-hat or ride note the beat plays most, or of the ride where it plays neither. With `--volumes played` they still
change volume: as a whole they are brought to the level of the section's own hi-hat and ride strokes, as far as 1 to 127
allows.

**Fills.** `4:small` ends every fourth bar of the section in a small fill, and where two fall on one bar the larger
number has it. A large fill is the whole bar. A small one is the beats that last 0.9 seconds, rounded up, and at least a
beat shorter than the bar, or a beat under that where two are left. The beat plays on until a 32nd note before the fill
starts.

The fills are the kick, snare and toms of recorded ones from the index, in the beat's meter and from within 15% of its
tempo, and among them are paradiddles round the toms that `arrange` writes itself. It looks for recorded fills a drummer
might play over the beat: in time with it, on two toms or more, going down the kit, and like the other fills near that
tempo. It varies them, such as rolls, double strokes and strokes traded between the hands and the kick, and may add a
stroke of the ride's bell where a fill leaves room for one. Fills from the beat's own group, or from a category with a
word in common with its own, are taken alone where there are enough of them, and `--category` holds the recorded ones to
the ones named. Where no recorded fill fits, the bar stays as it is, and the listing names it.

In a section that sets its fills, a bar of the beat that ends in a fill of its own plays the last bar before it that
does not, or where there is none the first one after it. Such a fill is where the hi-hat, ride and cymbals stop for the
last beat or more of a bar and the snare or toms go on, so a beat with no hi-hat, ride or cymbal has no fill of its own.
For this the hi-hat's pedal is not one of them, nor is a stroke on the downbeat of a last bar that holds nothing else.

**Volumes.** With `--volumes auto`, a kick, a snare or hands with one velocity on 60% or more of their strokes take the
velocities of a livelier take from the index, a stroke at a time: same map and meter, near the tempo, the nearest kick
and snare. They are moved together to the drum's own level, none of them louder than that one velocity. Ghost notes and
other soft strokes, below 64, keep theirs and are not counted in the 60%, nor are fills. Then quarter-note hats or rides
that jump 25 or more from one stroke to the next are evened out. A fill laid in is always brought to the level of the
section's kick and snare, as a whole, so that its accents stay.

The file has one drum track in the beat's map, its tempo and its meter, at 960 PPQ. It ends with the last section, or
with a note that rings past it. A beat that plays straight through keeps its tempo changes, with its crashes and fills
set by the first tempo, and one that repeats with tempo changes is refused, as is a beat that changes meter. Controllers
and other messages are not carried over, and are counted. The listing gives each section's hands, crashes and fills, the
pattern that lent its volumes, and the seed: the same seed, beat and index write the same file.

| Flag | |
|---|---|
| `--sections TEXT` | the sections, as above (required) |
| `-o`, `--out FILE` | the file to write (required) |
| `--map MAP` | the drum map a file's notes follow; required with a file, and refused with a pattern, which has its own |
| `--track N` | read only track N of a file, counting from 1; repeat for more tracks |
| `--category NAME` | take recorded fills from this category only, whole value, any case; repeat for more. Of takes equally near in kick and snare, one from there lends its volumes first |
| `--volumes auto\|played` | change flat volumes, as above, or leave them (default `auto`, but `played` for a file that plays straight through) |
| `--seed N` | 0 or more; the seed that picks the fills (default: a new one, printed) |
| `--db FILE` | the index file. A file can be arranged with no index at all: then no fills are laid in and no volumes lent |
| `--force` | replace an existing `--out` file |

## Note maps

| Map | Source |
|---|---|
| `gm` | General MIDI Level 1 percussion, notes 35–81 |
| `addictive-drums-2` | the Addictive Drums 2 keymap published by its vendor |
| `drum-kit-designer` | Logic Pro's Drum Kit Designer, GM Standard input mapping, from Apple's published keymap |
| `drum-kit-designer-brushes` | Drum Kit Designer's brush snare kits, from the same keymap: the GM Standard keys and the brush keys below them |
| `ezbass` | EZbass's key switch layout published by its vendor, the controllers its manual reserves, and the keys the grooves it installs hold below that layout |

Each map gives notes a term such as `hihat open`. A note translates to the destination note with
the same term, else one whose term extends it, else the term less its last word. A choke or a
stick click never falls back onto a strike, nor to its first word alone, so a ride choke never
stops a crash. Terms and pairings are these tables' own choices, not the vendors'. Translation is
not always reversible: several Addictive Drums 2 snare strokes become one GM snare.

`drum-kit-designer-brushes` adds the brush keys below 31 — sweeps and circles that play for as long as the
key is held, a drag and two mutes — to the GM Standard keys, which translate as `drum-kit-designer`'s do. A
brush key never falls back onto a strike, so remapped to a kit without brushes it is counted, not turned into
a snare hit; a remap keeps each note's channel, which picks the hand. Drum Kit Designer's GM + ModWheel mode
has no map: it opens the hi-hat with the mod wheel, and a translation would have to guess where open starts.

`ezbass` is a bass map. It plays any pitch from 33 to 76 and names only the keyswitches below that range and
the controllers it reserves: 1 vibrato, 64 sustain, 67 damping. The keyswitches are the twelve of the layout, 21 to
32, from polyphony to legato (a loud mute is 27, a ghost note 28, a slide up 31), and four keys the grooves EZbass
installs hold with their notes: 15 marks a loud mute, 16 a ghost note, 17 a slide down and 19 a slide up. `groovebin
notes --map ezbass` names each keyswitch; `groovebin index --map ezbass` keeps the map with a bass library, which
records no drum feel and shows as a piano roll. A bass map and a drum map do not translate into each other, and
`groovebin remap` takes drum maps only.

EZbass numbers its keys with C3 = 60 where groovebin's note names have C4 = 60, and its open low E is key 40, which
groovebin calls E2. A bassline for another instrument has its low E on 28, among EZbass's keyswitches. Read such a line
with no `--map`, and move it up an octave to play it in EZbass, also with no `--map`:

    groovebin transform IN.mid -o OUT.mid --op add:pitch=12

## What a read and write keeps

Reading a file and writing it back keeps every note (start, length, channel, pitch, velocity and
note-off velocity), every other event at its tick, and each track's end. Events of different
kinds at one tick are written in a fixed order (controllers before a program change, so a bank
select applies to it), and a note-off with no note before it is dropped. An F7 escape is kept as an
escape and written back as one, and a SysEx split into packets is read as its packets and written
back the same way; a SysEx holding a data byte of 0x80 or more is refused.
