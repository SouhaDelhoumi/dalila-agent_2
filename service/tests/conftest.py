import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
DUMP = os.environ.get("AFI_DUMP", "/mnt/user-data/uploads/afi.sql")


@pytest.fixture(scope="session")
def db(tmp_path_factory):
    """Base SQLite construite depuis le vrai dump de l'AFI (tests sautés si le dump est absent)."""
    if not os.path.exists(DUMP):
        pytest.skip("afi.sql introuvable : définir AFI_DUMP")
    path = tmp_path_factory.mktemp("db") / "t.sqlite"
    script = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "sqlite_from_dump.py")
    subprocess.run([sys.executable, script, DUMP, str(path)], check=True, capture_output=True)
    from dalila.traitement.db import Database
    return Database(f"sqlite:///{path}")


@pytest.fixture(scope="session")
def agent(db):
    from dalila.agent.orchestrator import Agent
    return Agent(db)
