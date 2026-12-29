# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/).

## [0.18.0] — 2026-12-28

### Added
- `groovebin arrange`: one drum beat, from a file or the index, written as a song's sections. Each section sets its
  hi-hat or ride, a hat that opens into the next section, how often it crashes, and its small and large fills: recorded
  ones from the index that suit the beat, and paradiddles round the toms. Flat volumes take those of a livelier take.
- `groovebin bass --follow-toms`: the line runs down the scale with the drums' tom fills onto the next bar's bass note;
  `large` or a number picks which fills, and `--key` the scale.
- `library.arrange`: the same as library calls, in `sections` (`parse_sections`, `Section`, `NAMES`, `KEYS`, `HANDS`,
  `OPENING`, `SIZES`, `FILLS`, `MAX_CRASHES`), `source` (`file_beat`, `pattern_beat`, `Beat`, `cut`, `Cut`,
  `DEFAULT_BPM`) and `arrange` (`arrange`, `arranged_song`, `as_own_part`, `Arranged`, `VOLUMES`).
- `library.bass_toms`: `follow_toms` lays the runs over a finished `BassLine` and tells of them in a `TomRuns`,
  `tom_fills` finds a drum part's `TomFill`s and `chart_key` gives a chart's scale (`RUN_TOP`, `SOFTER`, `QUIETEST`,
  `LOUDEST`, `FLAM`, `CLOSEST`, `MIN_TOMS`).
- `library.bass_rules.BassLine.origins`: what each counted note of a line came from; `counted` takes the counts from it.
- `library.generate.ended`: notes ending by the next of their pitch.
- `library.bass_drums.bass_register`: the register a bassline is written in under a bass map, with its type `Register`.

### Changed
- The `ezbass` map has EZbass's keys where the instrument plays them, an octave above where it had them: keyswitches on
  21 to 32, notes on 33 to 76, and names for the keys 15, 16, 17 and 19 that its own grooves hold. Every command that
  takes the map reads keys 21 to 32 as keyswitches, not notes.
- `bass --map ezbass`, and `bass --library` with a library in that map, write E2 to D4 where no register is given, in
  place of E1 to D3, where the lowest notes were EZbass's keyswitches. A register that reaches key 32 is refused.
- `bass --mute` writes key 27, which sounds a mute, in place of key 15, which is silent. `transform --op add:pitch=12`,
  with no `--map`, brings a line the rules wrote with `--map ezbass` and no `--low` or `--high` in an earlier release to
  the right keys, its mutes too. For a line from a library, run `bass --library` again.
- `library.bass_drums.bass_by_rules` and `bass_from_library` take None for either end of `register`, their default for
  both.
- `groovebin generate --rhythm` and `library.drum_picker.pick_drums` never pick a groove bar that holds a tom, and refuse
  a pool where every bar holds one. Fills keep their toms. The same seed can give another phrase than 0.17.1's.
- `library.drum_picker.least_cost` takes costs as floats: a bar at infinity is never picked.

## [0.17.1] — 2026-12-24

### Added
- `docs/capabilities.md`: what groovebin can do, in plain words.

## [0.17.0] — 2026-12-23

### Changed
- `library.riff.laid` repeats or cuts bars of any kind, not `RiffBar`s alone.

### Added
- `generate --follow-kick`: with a `--follow` file in 4/4, a kick written on the riff's notes and filled in from a
  real beat's, and a snare on beats 2 and 4, over the hands of one beat or, with `--follow-hands`, of the beats
  `--follow` alone picks. Soft kicks are raised, and with `--follow-hands` soft snares. A crash off beats 2 and 4 and
  off the riff's kicks is left out, unless the phrase keeps time on crashes. The listing gives the kicks the riff asks
  for, those filled in and the beat they are from, and the cymbals left out.
- `library.riff_kick`: a kick written on a riff's notes in 4/4, with a snare on beats 2 and 4, over the hands of one
  beat or of the bars a `pick` gives (`riff_strums`, `riff_kicks`, `kick_phrase`, `firmed`, `Strum`, `RiffKick`,
  `FOUR_FOUR`, `STEPS`, `EIGHTHS`, `BACKBEAT`, `BACK_EIGHTHS`).
- `library.riff.beats_or_refuse`, `library.riff.tempo_tie` and `library.riff.sixteenth`: the pool's beats or the refusal
  where there is none, how far a bar's tagged tempo is from another, and the sixteenth nearest a tick.

## [0.16.0] — 2026-12-22

### Changed
- `generate --follow` says no file has the name given where the text names no file and holds a character a lane does
  not, in place of a refusal about the lane or `--meter`.
- `generate --follow` picks beats in 2/4: there a snare or sidestick on any eighth after the first is a backbeat, and the
  hi-hat's pedal is a timekeeping stroke.
- `generate --rhythm` plays the typed kick and snare exactly in every groove bar, over the picked bars' hands, toms and
  other drums, with no sidestick where a snare lane is typed; its listing gives the strokes added and left out in place
  of the steps off.
- `library.generate.phrase` takes `rhythm=` and `voices=`: every groove bar then plays the typed lanes exactly
  (`library.played.play`), and `Phrase.played` gives each bar's strokes added and left out.
- `library.beat.timekeeping` takes `pedal`, which counts the hi-hat's pedal in.
- `library.generate.levelled` and `library.generate.crashed` are in `library.generate_joins`, and
  `library.generate.families` in `library.groove`; `library.generate` still imports all three.

### Removed
- `library.generate.HANDS`, `library.generate.voices` and `library.generate.drum_map`, which it imported from
  `library.groove` and `maps`.

### Added
- `library.played`: a typed kick and snare played in a phrase's groove bars (`play`, `check`, `Played`, `KICK`, `SNARE`,
  `SIDESTICK`, `OTHER`, `LOUD`, `DEFAULT_VELOCITY`).
- `library.riff.is_lane` and `library.riff.LANE_RULE`: whether text holds only a riff lane's characters, and the rule.
- `library.beat.TWO_FOUR`: `(2, 4)`, the meter whose backbeat `is_beat` reads by the eighth.

## [0.15.0] — 2026-12-20

### Changed
- `generate --follow` writes beats only (the usage page says what one is, and the tempo it is read at), each pattern
  played from its first bar in its own order, and of those the phrase with the fewest misses of the riff's notes, a
  change of pattern counting as 3. The riff's rests and entries no longer count. With `--follow`, a `--fills` fill
  plays at most 13.1 strokes a second.
- `generate --follow`'s listing gives the misses, the changes of pattern and how many of the pool's patterns are a
  beat, in place of the kicks and snares in a rest, the entries met and a line for each bar with a conflict.
- `generate --follow` refuses a pool with no beat at the riff's tempo, and `--fills` where no fill plays at most 13.1
  strokes a second.
- `library.riff.CHANGE` is 3; `pick_riff` and `fit` take `bpm`; `misses` takes a `RiffBar` in place of an `Asks`;
  `Fit.bars` is a count, and `Fit` gains `beats`, `patterns` and `bpm`.
- Requires pw-foundation `~=1.1`.

### Removed
- `generate --strike`; `--s` stands for `--seed` again.
- `library.riff.REST_STEPS`, `library.riff.Asks`, `library.riff.asks`, `library.riff.Conflicts`,
  `library.riff.conflicts` with `Conflicts.total`; `Fit.rests`, `Fit.entries`, `Fit.kicks`, `Fit.snares` and `Fit.met`; `pick_riff`'s
  `strike`.

### Added
- `groovebin diff A.mid B.mid`: every note and other event where two MIDI files differ, with `--map`, `--track` and
  `--json`; it exits 0 when it finds no difference, 1 when it finds one, and 2 when it could not compare them.
- `compare.compare`, with `Difference`, `TrackDifference` and `Changed`: where two songs differ, as a value.
- `song.usable_tempo` and `song.usable_meter`: whether `tempo_map` and `meter_map` use an event.
- `library.beat`: what a beat is at a tempo (`is_beat`, `beats`, `fits_tempo`, `heard`, `bar_seconds`, `timekeeping`,
  `toms`, `MAX_STROKES_A_SECOND`, `MAX_TIMEKEEPING_A_SECOND`, `MIN_TIMEKEEPING`).
- `library.riff.laid`: a riff repeated or cut to a phrase's bars.
- `library.drum_picker.least_cost`'s `first_only`: each pattern entered at its first bar only.

## [0.14.0] — 2026-12-17

### Added
- `generate --follow` picks the drum bars that sit with a riff, read from a `.mid` file (`--follow-track`,
  `--follow-map`) or typed as a lane: the fewest kicks and snares in its rests and entries with neither, a change of
  pattern counting as one. A kick or snare played just ahead of a bar line counts in the next bar, and a sidestick
  as a snare. The listing says what is left.
- `generate --strike` takes, among phrases that sit with the riff equally, the one whose kick and snare are nearest its
  notes.
- `library.riff`: a riff as bars of sixteenths (`RiffBar`, `riff_bars`, `parse_lane`), what it asks of each bar
  (`Asks`, `asks`, `Conflicts` with `Conflicts.total`, `conflicts`, `misses`), drum bars picked to it (`pick_riff`,
  `Fit` with `Fit.kicks`, `Fit.snares` and `Fit.met`, `fit`), and the rule's two numbers, `REST_STEPS` and `CHANGE`.
- `library.drum_picker.least_cost`: the cheapest sequence of a pool's bars, given each bar's cost at each place.
- `library.generate.Bar.carried` and `Bar.sidestick`: whether a pool bar plays a kick or a snare onto the next bar's
  line, and its sidestick's steps; `library.generate.carried`, which reads the first from a bar's notes;
  `library.groove.sidesticks`, the notes a drum map calls sidestick.

### Changed
- `generate` without `--meter` or `--bars` exits 1 with its own message, in place of argparse's usage and exit 2; both
  may be left out with a `--follow` file, and `--bars` with a typed lane.
- `generate --s` and `--fo` no longer stand for `--seed` and `--force`: `--strike` and `--follow` begin the same way.
- `search --like` and `feel --from` read a pattern id too long to be a file's name as an id, where on Python 3.12 and
  3.13 they answered "File name too long".

## [0.13.0] — 2026-12-15

### Changed
- `bass`, and `harmony.refuse_narrow` wherever the library calls it, refuse a register whose low note is above its
  high note saying "a register of 64-50 is upside down: its low note is above its high note", in place of "a register
  of 64-50: a register holds 12 notes or more".
- `index` refuses an index path that goes through a file, naming the file, before its "indexing" line, in place of
  "File exists" or "Not a directory" after it.

### Fixed
- `index` refuses a folder with no `.mid` or `.midi` file under it and leaves an index already there as it was, where
  it replaced that index with an empty one.

## [0.12.0] — 2026-12-06

### Added
- `transforms.parse_steps`, `apply_steps` and `transform_song`: `transform`'s steps as library calls, over one
  Part or a song's tracks, with the steps `OpsStep` and `PresetStep` (a `Step` is either), the results `Stepped`
  and `Transformed`, and the order checks `reads_key`, `refuse_follow_order` and `refuse_moved_keys`.
- `library.bass_drums.bass_by_rules` and `bass_from_library`: `bass`'s line over a drum part as library calls, with
  `FromLibrary` and `refuse_keyswitch_register`; `library.bass_rules.TooFewTicks`, the refusal of a PPQ under 8, and
  `too_few_ticks`, which makes one.
- `library.bass_tones`: which pitch a bass note takes by rules (`degree`, `approach`, `nearest`), with the measured
  `DEGREES` and `APPROACHES`.
- `library.bass_rules.CloseChords`, the refusal of chords that start a 32nd note or less apart, holding their ticks.
- `harmony.into_register`: a pitch moved by octaves into a register, and `harmony.refuse_narrow`, the refusal of a
  register that holds fewer than 12 notes or is upside down, which it makes; `transforms.theory.no_hold`, the
  `Hold` that keeps no pitch, the `hold` default of `scale_quantize`, `diatonic`, `change_key` and `follow`.
- `index` names the first five files that did not parse, each with why, and counts the patterns with no notes;
  `search --failed` lists every file that did not parse.
- `library.search.failed` and `library.show.not_parsed`: the files that did not parse, and one of them as a line.
  `library.index.refuse_source`: `build`'s refusals of its source and target, made before it reads anything.
  `library.index.build` counts the patterns with no notes as `empty`, and an index keeps the path and the map
  it was built from.
- `docs/cookbook.md`: five jobs from start to finish, each command with what it prints.

### Changed
- `bass` by rules refuses a chart under which the line would have no note, keyswitches aside.
- `transform`'s line for a track with no notes says "no notes" in place of "0 of 0 note(s) selected".
- `bass` by rules names the bar where a chord starts a 32nd note or less before the next, in place of two ticks.
- `bass`, `library.bass_rules.bass_line` and `library.bass_picker.lay` refuse a register of fewer than 12 notes, or
  upside down, saying "a register holds 12 notes or more", in place of "a register spans at least an octave".
- `transforms.follow` refuses a register of fewer than 12 notes, or upside down, saying "a register holds 12 notes or
  more", in place of "is narrower than an octave".
- `bass --roots-from` by rules, over drums of 8 ticks a quarter note or more, refuses a file that gives no chord over
  the drums' bars naming the file, where it said "no chords given" or met a later refusal, among them a `--low` or
  `--high` that is not a note name and a register reaching `--map`'s keyswitches.
- An index in a layout this version does not read is refused with the `groovebin index` command that builds it again.
- Module constants renamed: `timing.DEFAULT_TEMPO` to `DEFAULT_TEMPO_USEC`, `library.generate.DEFAULT_TEMPO` to
  `DEFAULT_BPM`, `library.sidecar.QUALITIES` to `THIRD_QUALITIES`, `library.feel.GRIDS` to `TEMPLATE_GRIDS`,
  `library.names.ROLES` to `ROLE_PATTERNS`.
- The package description names the bassline; the project page is its Homepage URL.
- `transforms.Operation`'s `value` and `transforms.apply`'s take a list of two as a crescendo's pair in their types, as
  they did when run.
- Text from the command line that holds a character that does not print is shown in quotes as `repr` writes it in an
  error as well as on stdout, an argument the command does not take included but not an abbreviated flag that could
  match several, and so is such a name `index`, `search` or `show` prints from an index.

### Removed
- `maps.DrumMap`, an alias of `maps.NoteMap`.
- `library.bass_rules.DEGREES`, now in `library.bass_tones`; `library.bass_rules.Chord`, an import of
  `harmony.Chord`; and `library.search.QUALITIES`, an import of `library.sidecar.QUALITIES`.

### Fixed
- A MIDI file a command reads that is missing, or is a folder, is refused as "no file at PATH".
- A file holding a meta event of type 0x80 or more is refused naming its track and tick.
- A number with a separator character (U+001C to U+001F) beside it is read as that number where Python's own error
  stopped the command, among them a bar or BPM in `tempo --set`, `--ramp` and `key --set`, a `transform --preset`
  value and a `MidiDb.csv` meter.
- `search` lists no pattern with no notes.
- `index` prints nothing before it refuses a source that is not there, or a target that is the CSV, is inside the
  folder, or is a file but no index, where it printed its "indexing" line first.
- A `MidiDb.csv` meter with whitespace that is not ASCII between a number and its `/`, a no-break space among them, is
  read as with an ASCII space there, where it was left unread.
- `transform` refuses `diatonic` and a `scale-quantize` with no key of its own after `change-key` when the key is the
  file's key signatures and they change key, where it read `change-key`'s key at every note.
- `bass --library --roots-from` refuses a file that gives no chord over the drums' bars naming the file, where it
  stopped with a traceback or met a later refusal, among them a `--low` or `--high` that is not a note name, a
  register of fewer than 12 notes, upside down or reaching the keyswitches, a seed under 0, and `--library`'s
  options and index.

## [0.11.0] — 2026-12-05

### Changed
- `bass --chords` by rules, with only rests over the drums and `--approach` above 0, is refused as a chart of rests,
  not for its approach rate.
- `bass` by rules refuses chords that start a 32nd note or less apart, the same chord repeated included.
- `bass` by rules refuses a drum file with fewer than 8 ticks a quarter note, naming it.
- `harmony.chart_spans`, and with it `bass`, `analyze` and `transform --preset follow`, refuses a chart bar
  with more chords and rests than ticks.
- `transform` names a `--preset follow=CHART` whose chart is refused by the whole `follow=CHART` text as given, quoted
  and escaped as Python's `repr` writes it, so the refusal is one line.
- `feel`'s first line names the `--from` file by its path as given, not its file name.
- `transforms.retimed` takes any sequence of notes or events.
- `Operation.value` and `transforms.apply`'s value are a number, a pair (`tuple[float, float]`) or None, where any
  sequence of numbers type-checked before.
- `transforms.velocity_band` and a crescendo from `transforms.operations` give the band as a pair.

### Fixed
- On stdout, text from the command line that holds a character Python does not count as printable is shown in quotes
  as `repr` writes it, whether a path (`index`'s folder and `--db` as `pathlib` writes them), a file name taken from
  one or other text; in an error that exits 1 each line break is written as `repr` escapes it, so neither adds a line.
- `bass` by rules writes each approach note at its drawn interval from the new bass note. The fifth goes a fourth
  below or a fifth above the new bass note, whichever is nearer the note before the approach, and when both are as
  near, the lower of those inside `--low` to `--high`. An approach that would fall outside `--low` to `--high`, or
  within a 32nd note after the start of the note before it, is left out. The new bass note takes the octave it would
  with no approach, so a line can sit an octave or more from 0.10.0's after one.
- The usage page and `transform --help` say that with a bass map a run of `--op` flags applies its pitch operations
  first, in a pass of their own.
- `song.rescale` keeps the part's `nested_ons`, as it keeps `orphan_offs`.
- `song.rescale`: of the notes of one pitch and channel that start on one tick at the new PPQ, where none rounds to a
  length, those that had a length and started on the earliest old tick of any that had a length keep one tick, and the
  rest keep none. The part's end, where it has one, is the later of its own end rounded half up and the latest note
  end. `analyze --drums`, `bass --roots-from` and `index` read files at other PPQs through it; an index built before
  keeps such notes at no length until `index` builds it again.
- `song.merged` keeps the tracks' `orphan_offs` and `nested_ons`, summed.
- The usage page and the `--mute` refusal no longer say that `--on kick,snare` leaves no snare open.
- The usage page says that `generate --crash` works before timing and velocity are humanised, that the downbeat
  is the bar's first 32nd note, that the hi-hat pedal keeps its stroke, and how loud a crash is with nothing on the
  downbeat: the fill bar's loudest note, its own crash included, else velocity 100.
- A `bass --mute` keyswitch ends by the next rest or the end of the last chord, as the line's notes do,
  and by the next keyswitch.
- The usage page and `bass_line`'s docstring say that a kick, or a snare given notes, in a rest a 32nd note or less
  before the chord after it can give that chord its bass note.
- `library.bass_rules.bass_line` gives the same line for its chords in any order, and refuses a chord with no
  length and chords that overlap.
- `roots` and `analyze` without `--json`, `bass` and `feel` say how many time signatures were skipped, as `notes`
  does.
- `feel --from FILE`, and `search --like FILE` without `--json`, say how many of that file's time signatures were
  skipped, on a line that leads with its path as given.
- In `bass` by rules, a stroke in the rest after a chord a 32nd note long or less, with no other stroke within a 32nd
  note of it, is no longer played on that chord; it can give the chord after the rest its bass note.

## [0.10.0] — 2026-11-30

### Added
- Python 3.14: tested in CI and named in the classifiers.
- `transforms.PresetValue` and `library.search.Filters`: the types of a preset's value and of the search filters.
- `accent` measured on Logic's Drummer: the usage page gives its median and middle half over the 20 acoustic styles.

### Changed
- The type annotations are checked with mypy, in CI and before a release. The signatures that moved to match the
  code: `Part` and `Song` take any iterable; `harmony.chart` returns chords only unless `rests=True`;
  `chart_spans` and `transforms.laid` take any sequence of bars; `transforms.retimed` returns a list of what it
  was given; `Operation.value` and `transforms.apply`'s value are a number, a pair or None; a preset's value in
  `parse_value`, `operations` and `run` is a `PresetValue`; `velocity_band` checks any value and returns the
  pair as a sequence of numbers; `library.sidecar.chords` and `read_beside` give None for an open last chord's
  end; `search`, `similar` and `full_rows` name the filters they take, so a dict of filters is typed `Filters`.
- `bass --chords` with only rests over the drums' bars is refused as a chart of rests.

### Fixed
- `bass --push`: the report's push count leaves out a note that was already on the new bass note.

## [0.9.0] — 2026-11-24

### Added
- `generate --rhythm LANES`: a phrase picked to a typed kick and snare, one pattern kept in its own order while it
  fits; the listing counts the exact bars, the steps off and the changes of pattern.
- `library.drum_picker.pick_drums`, and `generate.phrase(…, pick=)`.
- `bass --on kick,snare`: the snare strokes get notes as well as the kicks; the report counts them.
- `bass --root-only`: the chord's bass note in place of the chord tones drawn by rate.
- `bass --push`: notes in the last eighth before a change of bass note play the new bass note; the report counts
  the notes pushed.
- `bass_rules.bass_line(…, snare_hits=, root_only=, push=)`, and `BassLine.on_snares` and `.pushes`.
- `bass --chords` takes `-` or `N.C.` as a rest: no note starts or rings in it, and the chord after it gets no
  note of its own. `harmony.chart(…, rests=True)` reads one as None, `chart_spans` leaves a gap for it, and
  `bass_line` keeps out of the gaps between its spans.
- With `--push`, `--root-only` or a rest in the chart, `bass` writes no approach notes: `--approach` is 0 there
  unless given, and a rate above 0 is refused. `bass_line`'s `approach` defaults to None: the measured rate,
  or 0 with `push`, `root_only` or a gap before or between its spans.

### Changed
- `quantize:length=GRID` gives no note less than one GRID: a note shorter than half a grid takes one grid
  instead of 1 tick.

### Fixed
- Every number typed on the command line takes ASCII digits only: `--select` and `--op` values, tick counts,
  `search` ranges, `generate --meter`, note numbers, `--seed` and every numeric flag. `١٢`, `²` and `1_0` are
  refused by name instead of read as numbers or failing with Python's own message.
- An index of a MIDI CSV whose meter column holds a non-ASCII digit takes the file's own meter instead of failing.

## [0.8.0] — 2026-10-23

### Added
- `transform --preset follow=CHART`: a part's notes moved from the chords they were played over (`--chords`, else
  read from the notes) onto CHART's, each by its place in its chord; the run counts the notes that took the chord
  they lead into, ring into a chord they are not in, or doubled onto one pitch.
- `transforms.follow`, `Followed`, `chord_at` and `laid`; `presets.run(…, chords=)`. With a bass map, a note the
  move takes out of the map's range goes an octave the other way, and is counted.
- `transform --upper` (`follow(…, bass=False)`): the part is not the bass, so a slash chord reads as its chord.
- `harmony.revoice(…, own_tones=True)`: only the source chord's own third, fifth and seventh take the target's;
  over a chord with no third, a minor or major third takes the target's.

## [0.7.0] — 2026-10-23

### Added
- Dotted note values (`1/8.`, one and a half times the note) wherever a note value is taken: `transform`'s
  quantize grids, lengths, `--select` lengths and length presets, and `tempo --ramp` steps; `grid_ticks(…, dotted=True)`.
- `transform --select position=` takes a time from the file's start (`1:05.5`, `65.5s`) as well as bars, matched
  against each note's time to the millisecond; `parse_select(…, times=True)` returns it in milliseconds under `time`,
  and `transforms.time_ticks` converts it. `transform` reports skipped tempo events when it reads a time.
- `TempoMap.milliseconds(tick, ppq)` and `TempoMap.first_tick_at(ms, ppq)`: a tick's time to the millisecond, and back.

### Changed
- `transforms.note_value` returns `(denominator, triplet, dotted)`.
- `swing` refuses a dotted grid, as it does a triplet one.
- `notes` and `tempo` round each time half up from the tick's exact time.

### Fixed
- `transforms.note_value` takes ASCII digits only: `1/²` is refused as not a note value instead of with Python's
  own `int()` message.

## [0.6.0] — 2026-10-19

### Changed
- Depends on `pw-foundation~=1.0` instead of `pf-core`; imports are `pw_foundation.*`. The gate config is
  `.pw-guards.toml`.

## [0.5.0] — 2026-10-04

### Added
- `TempoMap.seconds(tick, ppq)` and `TempoMap.tick_at(seconds, ppq)`: ticks to seconds and back over the tempo map.
- Triplet note values (`1/8t`, `1/16t`, `1/2t` to `1/64t`) for `transform`'s quantize grids, lengths and `--select`
  lengths, and for `tempo --ramp` steps; `transforms.note_value` and `grid_ticks(…, triplet=True)`.
- `TempoMap.ramps(ppq)`: tempo ramps read from a run of tempo points (`timing.Ramp`).
- `TempoMap.with_point`, `TempoMap.with_ramp` and `timing.ramp_points`: tempo points and ramps written into a map.
- `timing.KeyMap`, `song.key_map(song)`, `song.skipped_keys(song)` and `song.key_signature(event)`: a file's key
  signatures.
- `song.with_tempo(song, tempos)` and `song.with_keys(song, keys)`: a song with new tempo or key-signature events in
  track 1.
- `harmony.Scale`, `parse_key`, `from_signature` and `signature_name`: twelve scale kinds, steps along a scale, and keys
  to key signatures and back.
- `notes` prints each note's time in minutes and seconds, the starting key signature, and how many key signatures
  and tempo events it skipped; `song.skipped_tempos(song)`.
- `groovebin tempo`: a file's tempo points and ramps with their bars and times; `--set` and `--ramp` write tempo
  changes into a copy.
- `groovebin key`: a file's key signatures and the scale its notes hold; `--set` writes key signatures into a copy.
- `transforms.scale_quantize`, `transforms.diatonic` and `transforms.change_key`: notes moved within a key.
- `transform` presets `scale-quantize[=KEY]`, `diatonic=N` and `change-key=KEY`, and `--key` for the key the notes
  are in (default: the file's key signatures, else an estimate). `--map` with a bass map keeps keyswitches at their
  pitch in every pitch step and refuses a step that would move a played note onto one.
- `groovebin anchors`: a drum file's kick, snare and hands lanes, bar by bar, and the file as `search --rhythm`
  lanes; `groove_text.lane` and `groove.landing_bar`.
- `roots -o FILE [--octave N]`: the chart's roots written as a MIDI file; `harmony.root_notes`.
- The index records each mapped pattern's accent profile and `accent`; `search --accent` filters on it, `show` prints
  it (`library.accent`).

### Changed
- `harmony` is a package (`chords`, `roots`, `scales`); every name it had imports from `groovebin.harmony` as before.
- Index schema 5: an index built by an earlier version is refused until it is built again.
- `TempoMap` keeps one point per tick, the later of two: the one in force.
- Requires pf-core `~=0.25.0`.

### Fixed
- `roots` on a bassline whose notes all have length 0 says no note is held, instead of "division by zero".
- The relative minor in a `scale` line, and `harmony.scale_name`, is spelled as its key signature: `E major / C# minor`,
  not `Db minor`.
- `random-velocity` with a negative value, and a `random` operation's negative spread through the library, are refused
  as `--op random:` is.

## [0.4.1] — 2026-09-30

### Changed
- Requires pf-core `~=0.24.0`.

## [0.4.0] — 2026-09-30

### Added
- The index records each pattern's feel when it has a drum map: a kick, snare and hands rhythm per bar on a
  sixteenth grid, and its density, syncopation, subdivision, eighth and sixteenth swing, and snare lag
  (`library.groove`).
- `search` filters `--density`, `--syncopation`, `--subdivision`, `--swing8`, `--swing16` and `--lag`, and
  `--like ID|FILE` ranks patterns by rhythm, nearest first (`search.similar`; `--like-map` for a file).
- `search --rhythm LANES` ranks against a typed rhythm, counting only the lanes given
  (`groove_text.parse_rhythm`); `show --rhythm` prints a pattern's lanes in that form
  (`groove_text.rhythm_text`).
- `show` prints a pattern's feel; `search --json` carries the feel columns.
- `docs/api.md`: using groovebin from Python, and adding a note map.
- `groovebin feel` lays a reference part's timing and accents — a `.mid` file or a library pattern — on a
  file's notes as a groove template, per voice with a drum map (`library.feel`).
- A `drum-kit-designer-brushes` map: Drum Kit Designer's brush snare kits, whose brush keys never fall back
  onto a strike.
- An `ezbass` bass map: EZbass's twelve keyswitches, its playable range and its reserved controllers.
  `notes`, `index` and `bass` take it, and `remap` translates drum maps only; `maps.note_map` loads any map,
  `maps.drum_map` only a drum map, and `maps.NAMES` stays the drum maps.
- A folder index reads the chord file EZbass keeps beside a groove (`.midchordinfo`): its chords, changes per
  bar and first chord's quality; `search --quality` and `--changes` filter on them and `show` lists them
  (`library.sidecar`).
- `groovebin bass`: a bassline over a drum file's kicks and a chord chart, or the chords another bassline
  implies, by rules measured on EZbass's own grooves; EZbass keyswitches for snare mutes
  (`library.bass_rules`). `--library` picks real bars from a bass library by how they meet the kicks and
  re-voices them onto the chart (`library.bass_picker`, `harmony.revoice`).
- `groovebin analyze`: a bassline's rhythm, how it sits with a drum part's kick and snare, and how it plays
  a chord chart (`library.bassline`).
- `harmony`: pitch classes, chord symbols and chord charts in plain Python, and `roots`: the chords a bassline
  implies. `groovebin roots` prints them as a chart.
- `harmony.scale_of`: the scale a line holds, a major key and its relative minor, from Krumhansl and Kessler's
  key profiles; `roots` and `analyze` print it.
- `generate --crash` puts a crash on the downbeat after each fill; `generate --level` levels each bar's
  velocities to the phrase's kick and snare median. Without them a seed gives the same notes at the same
  times it always has.

### Changed
- Index schema 4: each pattern keeps its channel events beside its notes (`library.blobs`, `Pattern.events`,
  `Pattern.bar_events`); an index built by an earlier version is refused until it is built again.
- A search range takes negative bounds (`<-10`, `--lag=-20--5`).
- `generate` ends each note by the next note of its pitch, so a reader pairs every note-off with its own note.

### Fixed
- `remap` and `transform` count the note-offs the input left ambiguously paired and the pairs of one pitch
  the run nests on separate lines; one pair that was both was counted twice.

## [0.3.0] — 2026-09-17

### Added
- `maps.landings`, `maps.folds` and `maps.collisions`: a Part's (channel, destination pitch) landings, the
  destinations more than one source pitch reaches, and the two over one Part. Landings take `unmapped` and
  read polyphonic aftertouch keys as well as notes.
- `song.skipped_meters`: how many of a song's time signatures `meter_map` leaves out.
- `Part.nested_ons`: the note-offs that found two of their key open.
- `library.default_db(cache_home)`: the index path, the cache root passed in, an empty one read as unset.
- `transforms.PartWording`: a refusal whose wording names the Part.

### Changed
- `write` is groovebin's own serializer; mido is a test dependency only.
- `remap` merges every covered track's landings and names each destination note more than one source pitch
  reaches, a kept unmapped pitch included.
- `notes` and `transform` print how many time signatures were skipped; `notes` also reports the same-pitch
  pairings the file left open and the note-offs it dropped, as `remap` and `transform` do.
- The note-off and same-pitch warnings count the whole file, not the tracks `--track` named.
- `index` records no meter for a file whose only time signatures the meter map cannot use, rather than the
  4/4 the map falls back to.
- The command line says "track" where the library says "part": it rewrites a `PartWording` refusal and
  leaves every other message as it reads.
- `_parsers.default_db` resolves `XDG_CACHE_HOME` through pf-core.

### Fixed
- A SysEx split into packets reads as its packets, and an F7 escape stays an escape, its bytes untouched,
  a status among them included.
- A time signature the file's PPQ cannot hold in whole ticks is skipped rather than failing `notes`,
  `transform` and the index.
- The nested same-pitch warning counts the input's ambiguous pairs, not only the output's.
- `apply`, `apply_all`, `operations` and `velocity_band` refuse a value of the wrong shape with a
  `ValueError`; `write` refuses a song with no track, and a `Song` a PPQ below 1.
- A date in a path (`2024-08-16`) no longer reads as a meter hint; a meter beside a hyphen or a slash
  (`Rock 6-8-A`, `3/4-Fill`) still does.
- `transforms.delete` drops a deleted key's polyphonic aftertouch with its notes.
- `transform --seed` refuses a non-decimal digit such as `²`; `search --limit` refuses a value past what
  sqlite counts before the query runs.
- A refusal that quotes a file name or a `--select` condition comes back as the user typed it.

## [0.2.0] — 2026-09-15

### Added
- `groovebin transform`: notes selected by position, pitch, velocity, length and channel (`--select`, read once
  for the whole run), changed by `--op` set, add, mul, min, max, random, flip, quantize, crescendo, exp and
  reverse, or by a `--preset`: humanize, fixed-velocity, velocity-limit, random-velocity, crescendo,
  reverse-position, reverse-pitch, exp-velocity, fixed-length, max-length, min-length, half-speed,
  double-speed, legato, staccato and swing; `--presets` lists them, `--seed` repeats a run. An operation writes
  only the field it names, a position quantize snaps to the grid lines of the note's bar, and the run reports
  same-pitch note pairs its result leaves nested and note-offs dropped on read, as `groovebin remap` does.
- Library: `transforms` is a package — `select`, `apply`, `apply_all`, `humanize`, `position_ticks`, `stretch`,
  `note_lengths`, `velocity_curve`, `swing`, and the preset table with `run`.

### Fixed
- A tick gap past the 268435455 a variable-length quantity can hold is refused on write, and a delta time of
  more than four bytes is refused on read.
- The nested-note report says "note pair(s)", which is what it counts.

## [0.1.0] — 2026-09-15

First release.

### Added
- `groovebin remap`: translate a MIDI file's drum notes and polyphonic aftertouch keys from one note map to
  another, scoped by `--track` and `--channel`; notes with no counterpart are kept or dropped (`--unmapped`).
- `groovebin notes`: a file's tracks and notes with bar positions and stroke names.
- `groovebin index`: a sqlite pattern library from a folder of `.mid` files, labelled from their paths, or
  from a `MidiDb.csv`.
- `groovebin search` and `groovebin show`: filter patterns by label, role, meter, tempo, swing and intensity;
  draw one as drum lanes or a piano roll.
- `groovebin generate`: a drum phrase picked bar by bar from library bars, with fills and a repeatable seed.
- Note maps `gm` (General MIDI Level 1 percussion), `addictive-drums-2` and `drum-kit-designer` (GM Standard
  input mapping).
- Library: Standard MIDI File read and write (format 0 and 1) through paired notes and every other event,
  tempo and meter maps, note transforms (transpose, velocity, shift, delete, quantize, merge), map
  translation, and section planning (`library.compose`).
