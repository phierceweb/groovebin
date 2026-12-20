"""The diff command: where two MIDI files differ."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pw_foundation.exceptions import InvalidInputError

from . import _views
from ._files import named
from ._given import given
from ._views_diff import difference_lines, difference_record, same_line
from .compare import compare
from .midi import read


def cmd_diff(args: argparse.Namespace) -> int:
    (data_a, a), (data_b, b) = (named(path, lambda data: (data, read(data))) for path in (args.first, args.second))
    first, second = given(Path(args.first).name), given(Path(args.second).name)
    for number in args.track or ():
        if not 1 <= number <= max(len(a.tracks), len(b.tracks)):
            raise InvalidInputError(f"track {number} is in neither file: {first} holds {len(a.tracks)} track(s) and "
                                    f"{second} {len(b.tracks)}")
    diff = compare(a, b, tracks=args.track)
    if args.json:
        print(json.dumps(difference_record(first, second, a, b, diff, data_a != data_b), indent=1))
        return 0 if diff.same else 1
    lines = [same_line(first, second, args.track, data_a != data_b)] if diff.same else \
        difference_lines(first, second, a, b, diff, args.map)
    print("\n".join(lines))
    if ambiguous := sum(t.nested_ons for t in a.tracks + b.tracks):
        print(_views.ambiguous_warning(ambiguous))
    return 0 if diff.same else 1
