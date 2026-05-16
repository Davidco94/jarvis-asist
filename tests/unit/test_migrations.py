"""US-X.8: smoke-check that the Alembic migration tree loads cleanly.

A live `alembic upgrade head` against Postgres is verified manually in dev and
covered by an integration test in a later slice. This unit test guards against
the cheaper failure mode: a syntax error or import bug in the migration file
that breaks `alembic` startup entirely.
"""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_alembic_config_loads() -> None:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    assert config.get_main_option("script_location") == "migrations"


def test_single_initial_revision_is_head() -> None:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    scripts = ScriptDirectory.from_config(config)
    heads = scripts.get_heads()
    assert list(heads) == ["0001_phase_1_initial"]


def test_initial_revision_has_no_parent() -> None:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    scripts = ScriptDirectory.from_config(config)
    rev = scripts.get_revision("0001_phase_1_initial")
    assert rev is not None
    assert rev.down_revision is None
