# groovebin cookbook

Five jobs from start to finish, each as the command, what it prints and the one thing to know about it.

Every flag is in [usage.md](usage.md) and the Python library in [api.md](api.md). The output below comes from a
small made-up library of General MIDI grooves in a folder `grooves`, and a groove of your own, `groove.mid`;
[tests/test_cookbook.py](../tests/test_cookbook.py) builds both and checks that every command prints what this page
shows. Your ids, counts and picks will differ.

---

## Table of Contents

- [Move a groove to your kit](#move-a-groove-to-your-kit)
- [Find grooves like this one](#find-grooves-like-this-one)
- [Drums to a rhythm](#drums-to-a-rhythm)
- [Bass to the drums](#bass-to-the-drums)
- [Hear it](#hear-it)
- [Adding a recipe](#adding-a-recipe)

## Move a groove to your kit

```console
$ groovebin remap groove.mid --from gm --to addictive-drums-2 -o groove-kit.mid
28 of 28 note(s) remapped gm -> addictive-drums-2
out : groove-kit.mid
```

`remap` moves each note, and its aftertouch, to the key that plays the same drum on the other kit, where that kit
has one; the rest of the file is written back unchanged.

## Find grooves like this one

```console
$ groovebin index grooves --map gm
indexing the .mid files under grooves
  6 pattern(s) indexed, 0 not parsed, 0 duplicate(s) skipped

out : ~/.cache/groovebin/library.sqlite
$ groovebin search --like groove.mid --like-map gm --limit 3
3 pattern(s) (limit reached)
    1.0  e71f18d6b0  4/4    100.0  beat  2   verse      Rock             Straight                 verse 2
    2.0  7781a08712  4/4    100.0  beat  2   chorus     Rock             Straight                 chorus
    2.0  9b83fb6efc  4/4    100.0  beat  2   verse      Rock             Straight                 verse 1
```

Index a folder once; `--like` then ranks its patterns by rhythm against your file, nearest first, the first column
the distance: about 1 for each kick or snare stroke that one bar has and the other lacks, and 0.5 for a hi-hat (its
pedal aside) or ride stroke, averaged over your bars.

## Drums to a rhythm

```console
$ groovebin generate --meter 4/4 --bars 4 --rhythm "kick=x.....x.x....... snare=....x.......x..." --seed 1 -o drums.mid
pool: 10 beat bar(s) from 5 pattern(s), 1 fill bar(s)
seed 1: 4 bar(s) of 4/4, 52 note(s) in gm
  typed rhythm: the kick and snare as typed in 4 groove bar(s), 0 stroke(s) added and 0 left out, 0 change(s) of pattern
  bar 1   beat e71f18d6b0 bar 1 of 2
  bar 2   beat e71f18d6b0 bar 2 of 2
  bar 3   beat e71f18d6b0 bar 1 of 2
  bar 4   beat e71f18d6b0 bar 2 of 2
out : drums.mid
```

Type the kick and snare you want, a character per sixteenth (`x` a stroke, `.` none), and `generate` picks the real
bars from the index nearest it, staying on one pattern while it fits, then plays your kick and snare exactly over
their hi-hat or ride; the listing counts the strokes it added and left out.

## Bass to the drums

```console
$ groovebin bass --drums drums.mid --drum-map gm --chords "| Am | F | C | G |" --map ezbass --seed 1 -o bass.mid
bass over 4 bar(s) of drums.mid: 14 note(s), 12 on a kick, 3 chord change(s), 2 approach note(s)
seed 1
out : bass.mid
```

`bass` writes a line over the drums to the chart's chords, a bar to each cell between `|`, and the report counts its
notes and how many fall on a kick.

## Hear it

Open `drums.mid` and `bass.mid` in Logic Pro or any DAW, the drums on a drum instrument and the bass on a bass. For
Addictive Drums 2 or Drum Kit Designer, `remap` the drums to that kit first (`--to drum-kit-designer`), as in the
first recipe; `--map ezbass` already wrote the bass for EZbass. Any other bass sound plays that file an octave high: leave
`--map ezbass` out for one. A General MIDI player plays channel 10, where a
General MIDI drum file keeps its notes, as a drum kit; give the bass track a bass sound.

## Adding a recipe

Add a section with a `console` block: each command after `$ `, and under it what the command prints, trailing spaces
left off and the home folder written `~`. Give `tests/test_cookbook.py` any file the command reads and add the
section's heading to its list. The test runs the blocks in page order in one folder, so a recipe can use what an
earlier one wrote.
