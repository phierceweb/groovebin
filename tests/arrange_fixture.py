"""Made beats, fills and an index for the arrange tests, in Addictive Drums 2's notes: a lane is a string of
sixteenths, x a stroke at 100, X at 120, o at 70, s at 40."""

from collections.abc import Iterable
from pathlib import Path

from groovebin.events import Event, Note
from groovebin.library.arrange._fills import Found
from groovebin.library.arrange._takes import Take
from groovebin.library.arrange.source import Beat
from groovebin.library.index import build
from groovebin.midi import write
from groovebin.song import Part, Song
from groovebin.timing import TempoMap

MAP = "addictive-drums-2"
BAR, STEP = 3840, 240
NOTE = {"kick": 36, "snare": 38, "closed": 49, "shaft": 50, "pedal": 48, "a": 54, "b": 55, "c": 56, "d": 57, "bell": 58,
        "ride": 60, "ride2": 84, "crash": 77, "crash2": 79, "china": 81, "tom1": 71, "tom2": 69, "tom3": 67, "tom4": 65}
VELOCITY = {"x": 100, "X": 120, "o": 70, "s": 40}
FOUR = {"kick": "x.......x.......", "snare": "....x.......x...", "closed": "x...x...x...x..."}
OWN_FILL = {"kick": "x...............", "closed": "x...............", "snare": "....x.x.........", "tom2": "........x.x.....",
            "tom4": "............x.x."}


def bar(lanes: dict[str, str], at: int = 0, length: int = 120) -> list[Note]:
    return [Note(at + i * STEP, length, 10, NOTE[name], VELOCITY[c])
            for name, lane in lanes.items() for i, c in enumerate(lane) if c != "."]


def strokes(*bars: dict[str, str], ticks: int = BAR) -> list[Note]:
    return sorted((n for k, lanes in enumerate(bars) for n in bar(lanes, k * ticks)), key=lambda n: (n.tick, n.pitch))


def tempos(bpm: float | None) -> TempoMap:
    return TempoMap(() if bpm is None else ((0, round(60_000_000 / bpm)),))


def made(*bars: dict[str, str], bpm: float | None = 120, sig: tuple[int, int] = (4, 4), more: Iterable[Note] = (),
         map_name: str = MAP, **known) -> Beat:
    """A beat of ``bars`` with the notes ``more``; one with an ``id`` is a pattern's."""
    ticks = 3840 * sig[0] // sig[1]
    notes = sorted([*strokes(*bars, ticks=ticks), *more], key=lambda n: (n.tick, n.pitch))
    return Beat("beat", map_name, sig, len(bars), tuple(notes), tempos(bpm), **known)


def steps(notes: Iterable[Note], *names: str, at: int = 0, bars: int = 1, ticks: int = BAR) -> str:
    """The sixteenths of ``bars`` bars from tick ``at`` that hold one of ``names``, as a lane with | at each
    bar line."""
    pitches = {NOTE[name] for name in names}
    struck = {round((n.tick - at) / STEP) for n in notes if n.pitch in pitches}
    each = ticks // STEP
    return "|".join("".join("x" if b * each + i in struck else "." for i in range(each)) for b in range(bars))


def smf(notes: Iterable[Note], *, bpm: float | None = 120, sig: tuple[int, int] = (4, 4), end: int | None = None,
        events: Iterable[Event] = (), ppq: int = 960) -> bytes:
    head = [Event(0, bytes([0xFF, 0x58, 4, sig[0], sig[1].bit_length() - 1, 24, 8]))]
    if bpm is not None:
        head.append(Event(0, b"\xff\x51\x03" + round(60_000_000 / bpm).to_bytes(3, "big")))
    return write(Song(ppq, 1, (Part(ppq, (), head), Part(ppq, notes, events, end=end))))


def fill(lanes: dict[str, str], velocities: Iterable[int] = (127, 96, 118, 88, 124, 101, 112, 92, 121, 105)) -> list[Note]:
    """One bar of ``lanes``, its strokes in order at ``velocities`` in turn."""
    each = list(velocities)
    ordered = sorted(bar(lanes), key=lambda n: (n.tick, n.pitch))
    return [Note(n.tick, n.length, n.channel, n.pitch, each[i % len(each)]) for i, n in enumerate(ordered)]


def found(ticks: int, notes: Iterable[Note] = (), kind: str = "roll", take: Take | None = Take("f1", "Metal", None, MAP, 120, 1920, ())) -> Found:
    """A fill to lay in, over ``ticks``, a recorded one unless ``take`` is None."""
    return Found(take, ticks, tuple(notes), kind, "f1")


SMALL = {"kick": "x...............", "closed": "x...x...........", "snare": "........x.......", "tom1": "..........x.....",
         "tom2": "............x...", "tom4": "..............x."}
LARGE = {"snare": "x.x.............", "tom1": "....x.x.........", "tom2": "........x.x.....", "tom4": "............x.x."}
BELL = {"snare": "x.x.............", "tom1": "....x...........", "tom3": "..........x.....", "tom4": "............x.x.", "kick": "......x.x......."}
OTHER = {"snare": "x...x...........", "tom1": "..x...x.........", "tom3": "........x.x.....", "tom4": "............x.x."}


def library(folder: Path, files: dict[str, bytes], map_name: str | None = MAP) -> Path:
    """An index of ``files``, each named ``Category/Group/Variant.mid``."""
    for name, data in files.items():
        path = folder / "beats" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    db = folder / "index.sqlite"
    build(db, folder=folder / "beats", map_name=map_name)
    return db
