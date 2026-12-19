from __future__ import annotations

import ast

import pytest

from typing_trainer.content import (
    LANGUAGES, SLOT_RANGES, ContentBook, builtin_routes, builtin_samples,
)
from typing_trainer.engine import TypingEngine
from typing_trainer.highlight import token_colors


def test_every_builtin_sample_is_within_declared_range() -> None:
    samples = builtin_samples()
    assert len(samples) == len(LANGUAGES) * len(SLOT_RANGES)
    for sample in samples:
        lo, hi = SLOT_RANGES[sample.slot]
        assert lo <= sample.length <= hi, (sample.id, sample.length, lo, hi)
        assert "\r" not in sample.text and sample.text.endswith("\n") is False
        assert not sample.text.startswith("\n")
        assert len(token_colors(sample.text, sample.language)) == sample.length


def test_python_samples_compile() -> None:
    for sample in builtin_samples():
        if sample.language == "Python":
            ast.parse(sample.text, filename=sample.id)


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("route_id", ["preset1", "preset2", "preset3", "preset4", "preset5"])
def test_every_language_can_start_every_route(language: str, route_id: str) -> None:
    book = ContentBook(builtin_samples(), builtin_routes(), [])
    route = next(r for r in book.routes if r.id == route_id)
    assert book.route_samples(route, language) is not None
    engine = TypingEngine.for_route(route, language, book.pick)
    assert engine.mode == "test" and engine.chances == 270
    assert engine.current_stage.name == "A"
    assert engine.current_part.committed == 0


def test_custom_sample_overrides_builtin_for_same_slot() -> None:
    from typing_trainer.models import Sample

    base = builtin_samples()
    custom = Sample("custom:1", "我的 A", "Python", "A", "print('override')\n")
    book = ContentBook(base, builtin_routes(), [custom])
    assert book.pick("Python", "A") is custom
    route = builtin_routes()[0]
    engine = TypingEngine.for_route(route, "Python", book.pick)
    assert engine.current_part.text == custom.text
