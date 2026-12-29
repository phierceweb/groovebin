# <img src="https://raw.githubusercontent.com/phierceweb/groovebin/main/.github/images/icon.png" alt="" width="32" height="32" align="absmiddle"> groovebin

[![PyPI](https://img.shields.io/pypi/v/groovebin)](https://pypi.org/project/groovebin/) · [Project page](https://phierceweb.com/projects/groovebin/)

When there's no full band for a demo, the drums and the bass are MIDI. groovebin writes and edits those parts
from the command line or from Python, with no DAW or plug-in installed or running.

![A one-bar grid of kick, snare and hands, above the groovebin search command that spells out the same strokes and the five patterns it found.](https://raw.githubusercontent.com/phierceweb/groovebin/main/.github/images/rhythm-search.png)

<sub>The first bar of Logic's Pop Rock drummer style, and the five styles nearest to it in rhythm out of the twenty acoustic ones. The number is the distance, so 0.0 is Pop Rock itself. The rows here leave out the meter, tempo and type.</sub>

## Why groovebin

Writing MIDI drums and bass for quickly sketching ideas is critical to my songwriting process, and I built
groovebin to help with it:

- **Play a groove made for one kit on another.** Drum instruments don't agree on which note is which drum: a
  groove from Logic's kit played on Addictive Drums 2 turns every closed hi-hat into a click on the snare rim.
  `remap` moves each note to the same drum on the other kit and tells you what has no match. It knows General
  MIDI, Addictive Drums 2, and Logic's Drum Kit Designer with its brush kits.
- **Find a groove by how it feels instead of by its file name.** `index` reads a folder of patterns once, and
  `search` then finds them by section, meter, tempo and feel, or by rhythm, as in the picture.
- **Write drums to go with a riff.** Give `generate` a bass or guitar part as MIDI, and it picks the beats
  from those patterns whose kick and snare come nearest to the riff's notes. In 4/4 it can write the kick on
  the riff's notes instead. Or type a kick and snare, and it adds the hi-hat or ride of real bars.
- **Play one beat through a whole song.** Name the sections, and `arrange` keeps the beat's kick and snare and
  changes what is around them: a closed hi-hat in the verse, the ride and more crashes in the chorus, and fills
  from your own patterns.
- **Write a bassline over a drum part.** `bass` plays on the kick and follows your chords, typed or read from
  a bassline you have, and can run down the scale with the drums' tom fills. It works by rules, or with real
  bars from a bass library such as EZbass's.
- **Change a part you already have.** `transform` humanizes it, swings it, or moves it into another key or
  onto other chords. `feel` gives a programmed part the timing and accents of a played one.

groovebin comes with no patterns and makes no sound: `search` and `generate` work from your own folder of MIDI
files, and you open what it writes in your DAW. A command that changes a file writes a copy and keeps
everything else in it.
[docs/capabilities.md](https://github.com/phierceweb/groovebin/blob/main/docs/capabilities.md) says what it can do
in plain words.

Status: alpha. Commands, the library API and the index format may change before 1.0.

## Install

    pip install groovebin
    groovebin --version

Needs Python 3.12 or newer.

## Commands

    groovebin remap IN.mid --from drum-kit-designer --to addictive-drums-2 -o OUT.mid
    groovebin notes IN.mid --map gm
    groovebin tempo IN.mid --ramp 17-25:100-132 -o OUT.mid
    groovebin transform IN.mid -o OUT.mid --preset humanize --seed 7
    groovebin transform ezbass-line.mid -o OUT.mid --track 2 --map ezbass --preset change-key="E minor"
    groovebin index ~/Grooves --map addictive-drums-2
    groovebin search --role verse --meter 4/4 --tempo 90-110
    groovebin generate --meter 4/4 --bars 16 --fills --role verse -o verse.mid
    groovebin generate --meter 4/4 --bars 8 --rhythm "kick=x.......x.x..... snare=....x.......x..." -o beat.mid
    groovebin generate --follow bassline.mid --role verse -o verse.mid
    groovebin arrange 3f9c0a71be --sections "verse 8 | pre-chorus 8 | chorus 8" -o song.mid
    groovebin search --like 3f2a9c --beat
    groovebin anchors groove.mid --map addictive-drums-2
    groovebin feel programmed.mid --from played.mid --map gm -o felt.mid
    groovebin roots bassline.mid -o roots.mid
    groovebin bass --drums verse.mid --drum-map gm --chords "| Am | F G |" -o bass.mid

What it can do: [docs/capabilities.md](https://github.com/phierceweb/groovebin/blob/main/docs/capabilities.md).
Usage: [docs/usage.md](https://github.com/phierceweb/groovebin/blob/main/docs/usage.md).
Python API: [docs/api.md](https://github.com/phierceweb/groovebin/blob/main/docs/api.md).
Cookbook: [docs/cookbook.md](https://github.com/phierceweb/groovebin/blob/main/docs/cookbook.md).
Changes: [CHANGELOG.md](https://github.com/phierceweb/groovebin/blob/main/CHANGELOG.md).

## Develop

From a checkout:

    bin/run setup
    bin/run pytest
    bin/run lint        # ruff, the pw-foundation structural gate (300 soft / 500 hard lines) and mypy

See [CONTRIBUTING.md](https://github.com/phierceweb/groovebin/blob/main/CONTRIBUTING.md).

groovebin ships note-number tables only: no sounds, patterns or MIDI content from any vendor.
