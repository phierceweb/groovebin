# Using groovebin from Python

How to build on groovebin as a library: which layer to import for a job, the rules every function keeps, and how to add a note map.

This page is about code that imports `groovebin`. For the `groovebin` command, see [usage.md](usage.md); every command there is one call into the library described here.

---

## Table of Contents

- [The rules every layer keeps](#the-rules-every-layer-keeps)
- [Files and the note model](#files-and-the-note-model)
- [Timing](#timing)
- [Note maps](#note-maps)
- [Transforms](#transforms)
- [Harmony](#harmony)
- [The pattern library](#the-pattern-library)
- [Drum feel](#drum-feel)
- [Bass](#bass)
- [Comparing two songs](#comparing-two-songs)
- [Adding a note map](#adding-a-note-map)

## The rules every layer keeps

Do:
- Do your own file IO. The library reads and returns `bytes` (`midi.read`, `midi.write`) and never opens a file except the pattern index and the files you ask it to index. Write output atomically if a failed run must not leave half a file.
- Catch `ValueError` for anything the library refuses: malformed files (`midi.MidiFileError`, a subclass), out-of-range values, unknown map names. Expect `OSError` for a folder or index that is not there, `OverflowError` for a tick past what the index stores, and `sqlite3.Error` from a damaged index.
- Treat every function as pure: a transform returns a new `Part`, and `maps.remap` a new `Part` with a count of the notes that had no counterpart; each leaves its input alone, so you can keep both.
- Pass seeds for anything random (`generate`, `bass_line`, humanize presets). The same inputs and seed give the same result.
  A function in `transforms` given no seed uses 0, as `groovebin transform` does with no `--seed`.
- Run your type checker against it. The package ships `py.typed` and mypy checks its own annotations, so a signature says what the function takes and returns.

Do not:
- Expect logging, printing or environment reads below the command line. The library says nothing; `library.default_db(cache_home)` takes the cache folder from you instead of reading `XDG_CACHE_HOME`.
- Hard-code note numbers for a drum piece. Ask the map (`drum_map(name).family("kick")`, `library.groove.voices(name)`), so the same code works for every kit.

## Files and the note model

`midi.read(data)` gives a `song.Song`: its PPQ, its format (0 or 1) and a `Part` per track. A `Part` holds `events.Note`s — a note-on and its note-off paired into a start, a length, a channel 1–16, a pitch, velocities — and `events.Event`s, every other event kept as its file bytes. `midi.write(song)` gives the bytes back. A read and a write keep every note and event; only the order of different kinds at one tick is normalised.

Rules the model keeps, which callers get wrong:
- Pairing is first in, first out: a note-off closes the earliest open note of its channel and pitch. `Part.nested_ons` counts the note-offs that found more than one open, where the file left the pairing ambiguous; `song.nested_overlaps(part)` finds pairs a transform has nested so that a reader would swap their lengths.
- A `Part` sorts its notes and events on construction. Build one from any order.
- Ticks are the file's own. Use `song.rescale(part, ppq)` to bring parts from files of different PPQ onto one timeline, and `song.meter_map(song)` / `tempo_map(song)` for bars and tempo; bar 1 starts at tick 0.
- `song.merged(song)` gives every track as one `Part`, for anything that reads a whole file.

## Timing

`groovebin.timing` holds a file's tempo, meter and key signatures as maps over its ticks; `song.tempo_map(song)`, `song.meter_map(song)` and `song.key_map(song)` build them.

- `TempoMap.seconds(tick, ppq)` and `TempoMap.tick_at(seconds, ppq)` convert ticks and seconds, each stretch at its own tempo. A tick before the first tempo point runs at that point's tempo; a map with no points is 120 bpm.
- `TempoMap.milliseconds(tick, ppq)` is a tick's time in whole milliseconds, rounded half up from the exact time in integer arithmetic; `TempoMap.first_tick_at(ms, ppq)` is the first tick that reaches `ms`, for any whole number of milliseconds.
- `TempoMap.ramps(ppq)` reads tempo ramps out of the points: three or more points at most a quarter note apart whose bpm never turns back, ends where it did not start, and keeps to a straight line within 0.01 bpm and a microsecond's rounding; two ramps can share the point where they meet. A ramp is a view — `seconds` always counts the points themselves.
- `TempoMap.with_point(tick, bpm)` and `TempoMap.with_ramp(start, end, from_bpm, to_bpm, step)` return a new map; an edit first writes the tempo in force at tick 0 as a point there, so the bars before it keep their timing. `ramp_points` gives a ramp's points, one each `step` ticks at the line's bpm and the target bpm at the end, which `ramps` reads back as the same ramp when the step is at most a quarter note; a span of one step or less is refused, since its two points are a tempo step. Two points at one tick count once, as the later. `song.tempo_map(song)` skips a tempo of 0 or one not three bytes long, and `song.skipped_tempos(song)` counts those.
- `KeyMap` holds key signatures as (tick, sharps, minor), flats below 0. `at(tick)` is None before the first signature — a file that never says its key has none. `song.key_map(song)` reads them from every track, `song.skipped_keys(song)` counts the ones it could not read, and `song.key_signature(event)` reads one event.
- `song.with_tempo(song, tempos)` and `song.with_keys(song, keys)` give the song with those maps as its only tempo or key-signature events, all in track 1; every other event stays as it was.

## Note maps

A note map says what each note plays. Load one with `maps.note_map(name)`; use `maps.drum_map(name)` where only a drum map will do, since it refuses a bass map by name. `maps.NAMES` lists the drum maps, `maps.BASS_NAMES` the bass maps, `maps.ALL_NAMES` both.

- A drum map names every note it plays with a term — words from general to specific, `hihat open b`. `maps.translate(note, src, dst)` finds the destination note with the same term, else one that extends it, else the term less its last word; a term that leads with a non-strike word (`maps.NOT_STRIKES`: a choke, a stick click, a brush stroke) never falls back onto a strike. None means no counterpart.
- A bass map (`kind == "bass"`) plays any pitch in its `range` and names only its keyswitches, below the range, and the `controllers` it reserves. Use `NoteMap.is_keyswitch(pitch)` before moving a note's pitch: a transposed keyswitch is a different articulation.
- `maps.remap(part, src, dst, channels=, unmapped=)` translates a Part's notes and poly-aftertouch keys and counts what had no counterpart; it refuses a bass map and a drum map as a pair. `maps.landings` and `maps.folds` say which destination notes several source pitches reach.

## Transforms

`groovebin.transforms` edits Parts: whole-part edits in `edits` (transpose, quantize, shift, stretch, swing, velocity curves, merge, delete), selection and per-note operations in `select`, and Logic's Transform presets in `presets`.

- Select with `select(part, **conditions)`, which gives note indices, and pass them as a mask to `apply_all(part, mask, operations, seed=, meters=)`. A mask of None means every note.
- `parse_select` reads a position in bars under `tick`; turn it into ticks with `position_ticks(range, meters)`. A position written as a time (`1:05.5`, `65.5s`) is refused unless you pass `times=True`; it then comes back in whole milliseconds under `time`, for `time_ticks(range, tempos, ppq=)`, which reads each tick's time to the millisecond (`TempoMap.milliseconds`). Either way, pass the converted Range to `select` as `tick=`. `tick` and `time` are one field: when you merge several `parse_select` results, refuse a position given in both.
- `transforms.follow(part, mask, source, target, hold=, register=, bass=)` moves notes from the `harmony.Span`s they were played over onto another chart's, each by its place in its chord (`harmony.revoice(…, own_tones=True)`: only the chord's own third, fifth and seventh take the target's); a note a 32nd note or less before a change on either chart counts as on it, and a note the move takes out of `register` (a bass map's `range`) goes an octave the other way. Pass `bass=False` for a part that is not the bass: a slash chord then reads as its chord. It returns a `Followed`: the part, and what it could not keep — `anticipated`, `ringing`, `doubled` and `folded` counts — since it adds, drops and shortens nothing. Lay a chart over a part with `laid(chart, meters, end)`, or read the chords under a bassline with `harmony.roots`; `presets.run(…, "follow", chart, meters=, chords=)` moves the notes the same way, with spans on the song's timeline and `start`, but takes no register, reads every part as the bass, and returns only the part.
- Carry note identity across several passes in `Note.tag`: every transform keeps a note's tag, while indices change when notes re-sort.
- A refusal whose wording names the Part is a `transforms.PartWording`, a `ValueError`. Rewrite its wording for your users if you call the Part something else; leave every other message alone, since it may quote the user's own input.
- `transforms.theory` moves notes in a key: `scale_quantize(part, mask, keys)`, `diatonic(part, mask, steps, keys)` and `change_key(part, source, target)`. `keys` is one `harmony.Scale` or tick-ordered key points, so a modulating part keeps its keys; `change_key` reads its source at `at`, the part's first note by default, and when the target is major or minor rewrites the signature in force there as the target's and moves the part's other signatures by the same interval — except on a change of mode, which leaves those in other keys as they were. `scale_quantize` never picks a note outside 0–127. With no mask, polyphonic aftertouch moves with its notes. Pass `hold=note_map(name).is_keyswitch` so a bass map's keyswitches keep their pitch.
- A transform's steps as `groovebin transform` runs them: `parse_steps([("op", "add:pitch=2"), ("preset", "swing=62%")], ppq=)` reads them in order, consecutive operations grouped into one `OpsStep` and run in one pass (with a bass map, its pitch operations in a pass of their own first), each preset a `PresetStep`; `refuse_follow_order(steps, key_given=)` and `refuse_moved_keys(steps, keys)` refuse the orders the command refuses. `apply_steps(part, steps, meters=, seed=, selected=, keys=, chords=, bass_map=, start=)` runs them over one Part: `selected` is indices into its notes, followed through every step, and `start` places a part whose tick 0 sits later on the song's timeline, where `meters`, key points and chord spans stay. Notes keep their tags, and with a bass map its keyswitches keep their pitch and a step that would move a played note onto one is refused. It returns a `Stepped`: the part and follow's four counts, summed. `transform_song(song, steps, tracks=, select=, key=, chords=, bass_map=, bass=, seed=)` runs them over a song's tracks as the command does, the key and chart as the text a user gives, and returns a `Transformed`: the song, how many notes each track had selected, where the key and the chords came from, follow's counts, and the key signatures a change-key left. Where a refusal of these functions names a flag, it is one of the command's (`give --key`, `--chords:`). `transform_song` does not check how the command's flags combine, which the command does before calling it: among the inputs it takes that the command refuses are a key or chords no step reads, left unread, `bass=False` with no chords, which reads the chords from the notes, and a drum map with `follow` or a theory preset, which it reads as no map.

## Harmony

`groovebin.harmony` is pitch classes, chords and charts in plain Python.

- Read chords with `parse_chord("Am7/G")` and charts with `chart("| Am | F G | % |")` — bars of chords that share each bar evenly; with `rests=True` a `-` or `N.C.` is a rest, read as None, which `chart_spans` leaves as a gap between spans and `bass_line` keeps out of. `chart_spans(chart, meters, bars)` lays a chart over bars as `Span`s, repeating a shorter chart, and refuses a bar with more chords and rests than ticks.
- `roots(notes, meters, bars)` gives the chords a bassline implies, and `chart_text` prints them as a chart. Expect the root to match EZbass's labelled bass note on about nine beats in ten, and a power chord (`A5`) where the bass never plays the third; see [usage.md](usage.md#groovebin-roots) for the measurement.
- `scale_of(notes)` names the scale a line holds by the tonic of its major key; `scale_name` gives the major and relative-minor pair. Do not present the tonic as the key — a bassline seldom says which of the pair is home.
- `revoice(pitch, source, target)` moves a note played over one chord to fit another, keeping its role: the bass note, a third, fifth or seventh.
- `into_register(pitch, register)` moves a pitch by octaves into `register`, a (low, high) pair, and leaves one already inside where it is; a register that holds fewer than 12 notes, or is upside down, is refused, as `refuse_narrow(register)` refuses it.
- `Scale(tonic, kind)` is a key: major, minor, the other five modes, harmonic and melodic minor, the two pentatonics and blues. Read one with `parse_key("F# dorian")`. `below(pitch)` and `at(step)` count scale steps, which the theory transforms move by. `signature()` gives a major or minor key's (sharps, minor) from its tonic as spelled — `Gb` is −6, `F#` +6 — and `from_signature` / `signature_name` read one back.

## The pattern library

`library.index.build(db, folder=… | csv_path=…, map_name=…)` indexes a folder of `.mid` files or a `MidiDb.csv` into SQLite, replaced whole on success. Rows keep the notes and channel events at the index's 960 PPQ (`library.blobs`), labels from the paths, and — with a drum map — each pattern's feel; a folder index also reads the EZbass chord file beside each groove. A folder with no `.mid` or `.midi` file under it, and no subfolder that cannot be listed, is refused, and an index already at `db` is left as it was. The index keeps the source's resolved path; the counts `build` returns include `empty`, the parsed patterns with no notes, which every search leaves out.

- Search with `library.search.search(db, **filters)`, rank by rhythm with `similar(db, bars)`, and fetch one row with `get(db, id)`; `library.pattern.pattern(row)` turns a row into bars you can lay out. `failed(db)` lists the rows that did not parse, by file name, each with its `error`.
- Check the schema error, not the SQL error: an index in a layout this version does not read is refused with a `ValueError` that gives the `groovebin index` command that builds it again.
- `library.generate` picks drum bars into a phrase (`load_pool`, `phrase`, `phrase_song`); pass `phrase(…, pick=functools.partial(library.drum_picker.pick_drums, rhythm=bars, voices=voices))`, with the bars and voices `groove_text.parse_rhythm` gives, to pick them to a typed kick and snare instead, or with `library.riff.pick_riff` to sit with a riff; `library.compose` plans a part over a song's sections from one group. Neither writes a file. Pass `rhythm=bars, voices=voices` to `phrase` as well and the groove bars play those lanes as `generate --rhythm` writes them (`library.played.play`); the phrase's `played` then gives each bar's strokes added and left out.
- `library.riff` takes a riff as its rhythm alone, whatever holds it: `riff_bars(notes, meters)` reads notes at any PPQ and `parse_lane("x---..x-", (2, 4))` a typed lane, each into `RiffBar`s of sixteenths, and `laid(riff, bars)` repeats or cuts them to a phrase's bars. Pass `phrase(…, pick=functools.partial(riff.pick_riff, riff=bars, bpm=120.0))` to pick to it, beats only, read at `bpm` (None: each pattern at its own tagged tempo), and `fit(pool, phrase.picks, bars, 120.0)` for how the phrase sits with it: a `Fit` of its bars, its misses, its changes of pattern and how many of the pool's patterns are a beat. `library.beat` says what a beat is: `is_beat(bar, sig, bpm)` for a bar, `beats(pool, bpm)` for the pool of patterns whose every bar is one, and `fits_tempo(bar, sig, bpm)` for a fill. A pool bar holds whether it plays a kick or a snare onto the next bar's line in `carried` and its sidestick's steps in `sidestick`, both apart from `onsets`; `pick_riff` and `fit` read them. The terms are those of [usage.md](usage.md#groovebin-generate). Leave a bass map's keyswitches out of the notes yourself.
- `library.riff_kick` writes a kick on a riff in 4/4, which needs its notes, not its rhythm alone: `riff_strums(notes, meters)` reads them, at any PPQ, into each bar's `Strum`s (`step`, `note` as a pitch class, `velocity`), and `riff_kicks(strums)` gives the steps they ask for a kick on, a bit a sixteenth. `kick_phrase(pool, strums, bars=8, seed=1, bpm=120.0)` is the phrase `generate --follow-kick` writes and a `RiffKick`: the strums in its bars, the kicks `asked` for and `filled` in, the `beat` whose kick fills in (None where the pool has no beat to fill in from), each bar's `lanes`, and how many of the pool's patterns are a beat. Its `cymbals_left_out` counts the crashes, chinas and splashes of the picked bars left out for being on neither the snare nor a kick asked for, 0 where the phrase would strike them on at least twice as many sixteenths as it has bars. `kick_phrase` takes `phrase`'s `map_name`, `unmapped` and `level`, and no fills. Without `pick` the hands are one beat's; pass `pick=functools.partial(riff.pick_riff, riff=bars, bpm=120.0)`, with the `RiffBar`s of the same notes, for the phrase `--follow-hands` writes. A pick's `distance` is then the one that picker gives. With `pick`, the loudest snare on a beat 2 or a beat 4 takes, where it is softer than velocity 64, the middle velocity of the phrase's snares at 64 or more, as `--follow-hands` writes it. `firmed(phrase)` is the phrase with no kick softer than the middle one of its kicks at velocity 64 or more. Leave a bass map's keyswitches out of the notes here too.

## Drum feel

`library.groove` reads what a drum part plays through its map: `rhythm` gives each bar's kick, snare and hands onsets on a sixteenth grid, and `features` its density, syncopation, subdivision, eighth and sixteenth swing and snare lag. `bar_distance` and `distance` compare rhythms as `search --like` does; pass `voices` to count only some of them. `library.groove_text.parse_rhythm` reads typed lanes into bars and the voices they give, and `rhythm_text` writes bars back out, refusing a bar with no steps. `library.feel` takes a groove template from one part (`template`, `file_template`, `pattern_template`) and applies it to another (`apply_feel`). `library.accent` gives a part's accent profile — each voice's velocity per sixteenth over its own mean — and `accent`, the hands' beat-over-off-beat difference the index stores and `search --accent` filters on. `groove.bar_steps` and `groove.compound` give a meter's sixteenths a bar and whether its beat is a dotted quarter, and `groove.landing_bar` the bar a note counts in once it rounds to the grid.

## Bass

- `library.bassline.analyze(notes, meters, bars, bass_map=, drums=, drum_map=, spans=)` reports a line's rhythm, its lock with a drum part's kick and snare, and how it plays chord spans.
- `library.bass_rules.bass_line(kicks, snares, spans, ppq, seed=)` writes a line by rules — `snare_hits=` puts notes on the snare strokes too, `root_only=True` plays the chord's bass note in place of the chord tones drawn by rate, and `push=True` has a note in the eighth before a change of bass note, or a 32nd ahead of that eighth, play the new one. Among the inputs it refuses are a `ppq` below 8, a chord with no length, chords that overlap and chords that start a 32nd note or less apart. The `ppq` refusal is a `TooFewTicks`, a `ValueError`; the refusal of chords a 32nd apart is a `CloseChords`, a `ValueError` holding their start ticks as `first` and `second`, which `library.bass_drums.bass_by_rules` turns into the bar. `library.bass_picker` picks bars from a bass library (`load_bass_bars`, `pick_bass`) and lays them onto a chart (`lay`), re-voiced, with their keyswitches and controllers.
- `library.bass_drums` is `groovebin bass` as library calls. `bass_by_rules(drums, drum_map=, meters=, chart=, seed=)` takes the kicks, and with `snares=True` the snares, through the drum map, lays a chart read with `rests=True` over the drums' bars (or takes `spans=` in its place, a tick of the drums' bars they leave without a chord read as a rest), and refuses as the command does — a chart under which the line would have no note, keyswitches aside, among the rest; drums under 8 ticks a quarter note raise `bass_rules.TooFewTicks`, a `ValueError`. Where a chord is given, an approach rate above 0 over a rest can be refused before the drums' PPQ is, and is refused before the faults `bass_line` refuses in the chords, the seed, the register or the rate. `bass_from_library(drums, drum_map=, meters=, spans=, db=, seed=)` picks a library bar for each drum bar and lays it, as `--library` does, into a `FromLibrary` (notes, events, picks, keyswitches); it refuses spans that leave a tick of the drums' bars without a chord, as `--library` refuses a rest, and names another bass map as the command's `--map`.
- Kicks and snares come from `library.groove.voices(drum_map)`, never from note numbers.

## Comparing two songs

`compare.compare(first, second, tracks=None)` says where two `Song`s differ, as a `compare.Difference`: `format`, `ppq` and `track_count` as `(first, second)` where they differ, a `TrackDifference` in `tracks` for each compared track both songs hold that differs, and in `only_first` and `only_second` the numbers of compared tracks one song alone holds. Compared whole, `Difference.same` is true exactly when `first == second`. A `TrackDifference` holds `changed` (each a `Changed`: the two notes and the fields that differ, of `length`, `velocity` and `off_velocity`), `only_first` and `only_second` (notes), `events_only_first` and `events_only_second`, `reordered` and `notes_reordered` (the first song's ticks where events, or notes, both songs hold there stand in another order) and `end`. Positions and lengths are compared in quarter notes, so two PPQs compare; a note is the same note in both only at one position, channel and pitch. `tracks`, numbers from 1, limits the tracks compared and never the format, PPQ and track count; a number neither song holds is a `ValueError`.

## Adding a note map

1. Find a source first: a vendor's published keymap, a standard, or counts measured from files the instrument's own software wrote. A note no source names stays out — None beats a guess.
2. Write `src/groovebin/data/maps/<name>.json` with `source` (the document, its date or version, and any counts — never a private file or pack name), `note` (what is the source's and what is this table's choice), `prefer` and `notes`, each note with the source's `name` and a `term`. A bass map adds `"kind": "bass"`, `range` and `controllers`, and lists only its keyswitches, with terms that lead with `keyswitch`.
3. Choose terms that translate: reuse the words the other maps use for the same stroke, and lead a stroke that is not a strike with a word in `NOT_STRIKES`.
4. Add the name to `maps.NAMES` or `maps.BASS_NAMES`. The map-wide tests in `tests/test_maps.py` run over every drum map; for a bass map, pin its range, keyswitches and controllers as `tests/test_maps_bass.py` does. Add tests that pin how its notes translate to each other map of its kind.
5. Add a row to the note map table in [usage.md](usage.md#note-maps).
