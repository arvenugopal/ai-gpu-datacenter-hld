from pathlib import Path

import pytest

from aidc import config

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def design() -> config.Design:
    return config.load(ROOT / "config" / "sites.yaml")
