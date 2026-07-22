"""Fixture loading via importlib.resources.

Using the resource API (not path math from __file__) means the fixtures resolve
whether the package is run from source or installed as a wheel.
"""

from importlib.resources import files

from pydantic import TypeAdapter

from .models import Source

_sources_adapter = TypeAdapter(list[Source])


def read_fixture(name: str) -> str:
    return (files("cited_summary") / "fixtures" / name).read_text(encoding="utf-8")


def load_sources(name: str) -> list[Source]:
    # camelCase-free sources parse straight through; the aliases matter for claims.
    return _sources_adapter.validate_json(read_fixture(name))
