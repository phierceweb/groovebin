# What groovebin can do

What each groovebin command does with a MIDI file, or a folder of them, in plain words, and what it does not do.

Every flag is in [usage.md](usage.md), five jobs from start to finish are in the [cookbook](cookbook.md), and the
Python library is in [api.md](api.md).

---

## Table of Contents

- [How it works](#how-it-works)
- [Look inside a file](#look-inside-a-file)
- [Change a part](#change-a-part)
- [Find a pattern](#find-a-pattern)
- [Write drums](#write-drums)
- [Write a bassline](#write-a-bassline)
- [What it does not do](#what-it-does-not-do)
- [Adding a new command](#adding-a-new-command)

---

## How it works

groovebin reads and writes MIDI files with no DAW or plug-in installed or running. A command that changes a file
writes a changed copy, the one you name with `-o`; the file you started from is never touched. Open the copy in your
DAW to use it.

- **Each job is a command**, such as `groovebin remap groove.mid --from gm --to addictive-drums-2 -o groove-kit.mid`.
- **You name the kit.** The same drum is on different notes in different kits, so groovebin has to be told which one a
  part was made for: General MIDI (`gm`), Addictive Drums 2 (`addictive-drums-2`), or Logic's Drum Kit Designer
  (`drum-kit-designer`, and `drum-kit-designer-brushes` for its brush kits). For a bassline, `ezbass` tells it which
  keys are EZbass's keyswitches, and to write in the octave EZbass plays.
- **The patterns are yours.** Finding patterns, writing new drums and adding fills to a beat work from a folder of MIDI
  files you have. groovebin comes with none.

## Look inside a file

These read a file and change nothing.

- **Its notes.** The bar, time, velocity and length of each, and the drum it plays
  ([`notes`](usage.md#groovebin-notes)).
- **Its beat.** Where the kick, the snare and the hi-hat or ride fall in each bar, as lines such as
  `kick=x.....x.x..x....` ([`anchors`](usage.md#groovebin-anchors)).
- **Its tempo and key.** The tempo changes and ramps ([`tempo`](usage.md#groovebin-tempo)); the key signatures, and the
  scale a part fits ([`key`](usage.md#groovebin-key)).
- **What changed.** Where two files differ, note by note ([`diff`](usage.md#groovebin-diff)).
- **A bassline's chords.** The ones it implies, as a chart such as `| Am | F G |`
  ([`roots`](usage.md#groovebin-roots)).
- **A bassline against the drums and the chords.** How much of it falls on the kick, how many chord changes it lands on,
  and how long it holds each chord's root, third, fifth and seventh ([`analyze`](usage.md#groovebin-analyze)).

## Change a part

Each of these writes a changed copy. In a file with several tracks, name the one to change with `--track`.

- **Its kit.** Move a drum part onto another kit ([`remap`](usage.md#groovebin-remap)). Notes it finds no place for are
  counted, and you choose whether they stay or go.
- **Its notes.** Pick notes by bar, time, pitch, velocity, length or channel and change them, as Logic's Transform
  window does ([`transform`](usage.md#groovebin-transform)).
- **How it plays.** Humanize it, swing it, make it legato or staccato, hold its velocities inside a range, or take it to
  half or double speed ([`transform --preset`](usage.md#groovebin-transform);
  [`transform --presets`](usage.md#groovebin-transform) lists them all).
- **Its feel.** Give it the timing and accents of another file or pattern ([`feel`](usage.md#groovebin-feel)).
- **Its key.** Move it into another key or mode, put its stray notes on the scale, or move it up or down along the scale
  ([`transform --preset`](usage.md#groovebin-transform) with `change-key`, `scale-quantize` or `diatonic`).
- **Its chords.** Move it from the chords it was played over onto new ones
  ([`transform --preset`](usage.md#groovebin-transform) with `follow`).

The tempo and the key signatures belong to the whole file: set a tempo, or a ramp from one to another, with
[`tempo`](usage.md#groovebin-tempo), and key signatures with [`key`](usage.md#groovebin-key).

## Find a pattern

Point [`index`](usage.md#groovebin-index) once at a folder of MIDI files, or at the `MidiDb.csv` Addictive Drums 2 keeps
its patterns in, and name the kit they were made for. [`search`](usage.md#groovebin-search) then finds patterns:

- **By section, meter and tempo**, and beats apart from fills.
- **By feel.** How busy a groove is, how much it swings, how far behind the beat its snare sits.
- **By rhythm**, the nearest first. Like a groove you have ([`search --like`](usage.md#groovebin-search)), or like a
  kick, snare or hi-hat rhythm you type ([`search --rhythm`](usage.md#groovebin-search)).

[`show`](usage.md#groovebin-show) draws one as text.

## Write drums

These pick real bars from the patterns you indexed, but the first, which can start from a drum part of your own.

- **A beat as a whole song.** Name the sections, and one beat plays each of them its own way: a closed hi-hat in the
  verse, one that opens into the chorus, the ride and more crashes in the chorus, a small fill every four bars and a
  large one every eight ([`arrange`](usage.md#groovebin-arrange)).
- **For a section.** As many bars of verse, chorus or another section as you ask for, with a fill every fourth bar if
  you want one ([`generate`](usage.md#groovebin-generate), [`generate --fills`](usage.md#groovebin-generate)).
- **Smoother joins.** A crash after each fill, and the bars brought to one level
  ([`generate --crash`](usage.md#groovebin-generate), [`generate --level`](usage.md#groovebin-generate)).
- **Around a kick and snare you type.** It plays them exactly, over the hi-hat or ride of the real bars nearest them
  ([`generate --rhythm`](usage.md#groovebin-generate)).
- **To go with a riff.** Give it a bass or guitar part, as a MIDI file or typed, and it picks the beats whose kick and
  snare come nearest to the riff's notes ([`generate --follow`](usage.md#groovebin-generate)).
- **With the kick on a riff's notes.** For a MIDI file in 4/4, it writes the kick on the riff's notes and the snare on 2
  and 4, over the hi-hats and cymbals of a real beat ([`generate --follow-kick`](usage.md#groovebin-generate)).

## Write a bassline

- **To a drum part and a chord chart.** It plays on the kick, and on each chord change with the new chord's bass note
  ([`bass`](usage.md#groovebin-bass)).
- **Other ways to play it.** Add the snare, keep to the roots, or push
  ([`bass --on kick,snare`](usage.md#groovebin-bass), [`bass --root-only`](usage.md#groovebin-bass),
  [`bass --push`](usage.md#groovebin-bass)).
- **With the drummer's fills.** It runs down the scale with the toms into the next chord: on every tom fill, only the
  large ones, or every second one ([`bass --follow-toms`](usage.md#groovebin-bass)).
- **From real bars.** Picked from an indexed bass library that keeps its chords beside each groove, as EZbass's does,
  and moved onto your chords ([`bass --library`](usage.md#groovebin-bass)).
- **On the chords of a bassline you have** ([`bass --roots-from`](usage.md#groovebin-bass)).
- **The roots alone.** The roots of a bassline as a MIDI part, for another line to follow
  ([`roots -o`](usage.md#groovebin-roots)).

## What it does not do

- **It does not read audio.** A riff has to be a MIDI file, or typed.
- **It makes no sound.** Open what it writes in a DAW, on your own instruments.
- **It cannot hear.** Bars picked from different patterns can join awkwardly, and it cannot tell. Listen to what it
  writes before you use it.
- **It does not open a DAW's project.** Export the part as a MIDI file, and import what it writes.

## Adding a new command

1. Add a line for it in the section where a musician would look, in plain words, linked as the lines above are.
   `tests/test_docs.py` fails when this page leaves a command out.
2. Say what it does for the person using it. The flags and the exact rules go in [usage.md](usage.md).
