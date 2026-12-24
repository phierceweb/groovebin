"""Terminal output for the pattern library commands."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from ._given import given, shell_word
from .library.generate import Phrase
from .library.groove import VOICES
from .library.groove_text import rhythm_text
from .library.riff import Fit
from .library.riff_kick import RiffKick
from .library.search import MAX_QUERY_BARS
from .library.show import not_parsed


def _cell(value: object, width: int) -> str:
    """``value`` cut to ``width`` and padded to it; one shown in quotes as `repr` writes it is kept whole, past the
    width where it is longer, so it can push the columns after it out of line."""
    text = "" if value is None else f"{value:g}" if isinstance(value, float) else str(value)
    return (text[:width] if text == given(text) else given(text)).ljust(width)


FIRST_FAILED = 5


def indexed(counts: dict, first_failed: list[dict], *, db: Path | None) -> str:
    """The counts, then the first `FIRST_FAILED` rows that did not parse and how many more, with the command that lists
    them all, which gives ``db`` where the index is not the default."""
    empty = f"{counts['empty']} of them with no notes, " if counts["empty"] else ""
    line = (f"  {counts['parsed']} pattern(s) indexed, {empty}{counts['failed']} not parsed, "
            f"{counts['duplicates']} duplicate(s) skipped")
    if counts["chords"] or counts["unread_chords"]:
        line += (f"\n  {counts['chords']} with chord labels beside {'it' if counts['chords'] == 1 else 'them'}, "
                 f"{counts['unread_chords']} chord file(s) not read")
    line += "".join(f"\n    {not_parsed(r)}" for r in first_failed)
    if more := counts["failed"] - len(first_failed):
        line += f"\n    and {more} more; every one is listed by: groovebin search --failed" + (
            "" if db is None else f" --db {shell_word(db, path=True)}")
    return line


def failed(rows: list[dict], limit: int | None) -> list[str]:
    """`search --failed`'s listing: each row as `show` prints it."""
    return [f"{len(rows)} pattern(s) not parsed{' (limit reached)' if limit and len(rows) == limit else ''}",
            *(f"  {r['id']}  {not_parsed(r)}" for r in rows)]


def found(rows: list[dict], limit: int | None, *, distinct: int = 0) -> list[str]:
    """The listing; with ``distinct``, the query's distinct bars, rows lead with their distance from it."""
    head = f"{len(rows)} pattern(s){' (limit reached)' if limit and len(rows) == limit else ''}"
    if distinct > MAX_QUERY_BARS:
        head += f", compared on the first {MAX_QUERY_BARS} of the query's {distinct} distinct bars"
    lines = [head]
    for r in rows:
        kind = "fill" if r["is_fill"] else "beat" if r["is_beat"] else ""
        tempo = f"{r['tempo']:6.1f}" if r["tempo"] is not None else "     -"
        near = f"{r['distance']:5.1f}  " if "distance" in r else ""
        lines.append(f"  {near}{r['id']}  {_cell(r['meter'], 5)} {tempo}  {kind:4s}  {_cell(r['bars'], 3)} "
                     f"{_cell(r['role'], 10)} {_cell(r['category'], 16)} {_cell(r['group_name'], 24)} "
                     f"{_cell(r['variant'] or r['file'], 28)}")
    return lines


def picked(pool, ph, *, typed: Sequence[int] = ()) -> list[str]:
    """The pool, the seed and every pick, with the strokes a bar took and lost to a kick and snare played over it; with
    ``typed``, the voices of a typed rhythm, those of the whole phrase."""
    fills = f", {len(pool.fills)} fill bar(s)" if pool.fills else ""
    left = f"; {pool.left_out} pattern(s) with a bar in another meter left out" if pool.left_out else ""
    lines = [f"pool: {len(pool.bars)} beat bar(s) from {len(pool.patterns)} pattern(s){fills}{left}",
             f"seed {ph.seed}: {len(ph.picks)} bar(s) of {ph.sig[0]}/{ph.sig[1]}, {len(ph.notes)} note(s) in {ph.map}"]
    if typed:
        grooves = [p.replaces if p.fill else p.bar for p in ph.picks]
        changes = sum(pool.following(a) is not b for a, b in zip(grooves, grooves[1:], strict=False))
        lines.append(f"  typed rhythm: the {' and '.join(VOICES[v] for v in sorted(typed))} as typed in "
                     f"{sum(not p.fill for p in ph.picks)} groove bar(s), {sum(b.added for b in ph.played)} stroke(s) "
                     f"added and {sum(b.left_out for b in ph.played)} left out, {changes} change(s) of pattern")
    for k, p in enumerate(ph.picks, 1):
        line = f"  bar {k:<3d} {'fill' if p.fill else 'beat'} {p.bar.id} bar {p.bar.index + 1} of {p.bar.count}"
        if p.fill:
            line += f", replaces {p.replaces.id} bar {p.replaces.index + 1}, {p.distance} onset step(s) from it"
        elif ph.played and any(ph.played[k - 1]):
            line += f", {ph.played[k - 1].added} added, {ph.played[k - 1].left_out} left out"
        lines.append(line)
    if ph.level is not None:
        lines.append(f"  velocities levelled to a kick and snare median of {ph.level:g}")
    for k in ph.crashes:
        lines.append(f"  a crash on the downbeat of bar {k + 1}, after the fill")
    if ph.unmapped:
        kept = ", ".join(f"{pitch} x{n}" for pitch, n in ph.unmapped.items())
        lines.append(f"  no {ph.map} counterpart, {'pitch kept' if ph.unmapped_rule == 'keep' else 'dropped'}: {kept}")
    return lines


def followed(name: str, fit: Fit) -> list[str]:
    """How the phrase sits with the riff ``name``, and how many of the pool's patterns are a beat at its tempo."""
    return [f"follows {name}: {fit.bars} bar(s), {fit.misses} miss(es), {fit.changes} change(s) of pattern",
            _beats(fit)]


def _beats(found: Fit | RiffKick) -> str:
    at = "their own tempo" if found.bpm is None else f"{found.bpm:g} bpm"
    return f"  {found.beats} of {found.patterns} pattern(s) are a beat at {at}"


def kicked(name: str, tracks: int, ph: Phrase, kick: RiffKick, *, beats: bool) -> list[str]:
    """Where the kick written on the riff ``name``, read from ``tracks`` tracks, is from, what the phrase's bars took and
    lost to it and the snare, and the cymbals left out where there are any. ``beats``: more than one can be picked."""
    none = "no beat has its snare on 2 and 4 alone"
    if kick.asked or kick.filled:
        source = f"{kick.asked} from the riff, " + (f"{kick.filled} from the kick of {kick.beat.id}" if kick.beat else none)
    else:
        source = f"the picked {"beats'" if beats else "beat's"} own, the riff asks for none" + ("" if kick.beat else f" and {none}")
    cymbals = f"; {kick.cymbals_left_out} cymbal(s) left out" if kick.cymbals_left_out else ""
    return [f"follows {name}: {len(ph.picks)} bar(s), {kick.strums} strum(s) on {tracks} track(s)",
            f"  kick: {source}; a snare on 2 and 4; {sum(b.added for b in ph.played)} stroke(s) added, "
            f"{sum(b.left_out for b in ph.played)} left out{cymbals}", _beats(kick)]


def anchored(name: str, bars, meters) -> list[str]:
    """Each bar's lanes, then the whole file's lanes on one line, as `search --rhythm` reads them."""
    lines = [f"{name}: {len(bars)} bar(s), a sixteenth a step"]
    for number, bar in enumerate(bars, 1):
        if bar.steps:
            lines.append(f"bar {number}  {rhythm_text([bar])}")
        else:
            num, den = meters.meter_at(meters.bar_line(number))
            lines.append(f"bar {number}  - ({num}/{den} holds no whole number of sixteenths)")
    if not all(b.steps for b in bars):
        lines.append("no lanes for search --rhythm: a bar holds no whole number of sixteenths")
    elif not any(b.kick or b.snare or b.hands for b in bars):
        lines.append("no lanes for search --rhythm: no kick, snare or hands note")
    else:
        lines.append(rhythm_text(bars))
    return lines
