"""Shared test fixtures: generate the synthetic data once per test session into a temp folder."""
import pytest

from src.generator.generate import generate


@pytest.fixture(scope="session")
def raw_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("raw")
    generate(out)
    return out
