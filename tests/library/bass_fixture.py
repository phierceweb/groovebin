"""What the bass rule tests share: a 4/4 map at PPQ 960, kicks at one velocity, a chart laid as spans."""

from groovebin.harmony import chart, chart_spans
from groovebin.timing import MeterMap

PPQ, BAR = 960, 3840
FOUR = MeterMap(PPQ, ((0, 4, 4),))


def kicks(*ticks, velocity=100):
    return [(t, velocity) for t in ticks]


def spans(text, bars=2):
    return chart_spans(chart(text), FOUR, bars)


def rested(text, bars=2):
    return chart_spans(chart(text, rests=True), FOUR, bars)
