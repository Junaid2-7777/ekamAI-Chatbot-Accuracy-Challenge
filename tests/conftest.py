import pytest

from evaluation.postgres import cluster
from evaluation.practice import load, pack_path


@pytest.fixture(scope="session")
def pg():
    with cluster() as instance:
        yield instance


@pytest.fixture(scope="session")
def practice(pg):
    if not pack_path():
        pytest.skip("Private practice ZIP is not installed")
    db = pg.database()
    return db, load(db)
