import pytest
from alembic import command
from alembic.config import Config

from geo.build_learning import synthetic
from geo.build_learning.research import ResearchRegistry, train
from geo.build_learning.warehouse import Repository
from geo.studio.store import Store


def test_model_revocation_and_research_access(db):
    command.upgrade(Config("alembic.ini"), "head")
    repo = Repository(Store(db), "synthetic")
    registry = ResearchRegistry(repo)
    ds = synthetic()
    repo.save(ds)
    run = train(ds, "SYNTHETIC", "LINEAR")
    registry.record(run)
    registry.request(run["run_id"], "operator")
    with pytest.raises(ValueError):
        registry.select(run["run_id"], [], lambda _: None)
    with pytest.raises(ValueError):
        Repository(Store(db), "different").read(ds["dataset_version"])
    repo.revoke(run["source_ids"][0], "withdrawn")
    with pytest.raises(ValueError):
        repo.check_model(run)
