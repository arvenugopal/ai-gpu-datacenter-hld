from pathlib import Path

import pytest
import yaml

from aidc import config


def _write(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "sites.yaml"
    path.write_text(yaml.safe_dump(data))
    return path


def _raw(root):
    return yaml.safe_load((root / "config" / "sites.yaml").read_text())


def test_training_nodes_follow_ra(design):
    assert design.cluster("train-a").nodes == 31


def test_unknown_platform_rejected(tmp_path, root):
    data = _raw(root)
    data["sites"]["sin1"]["clusters"]["infer-a"]["platform"] = "nope"
    with pytest.raises(config.ConfigError, match="unknown platform"):
        config.load(_write(tmp_path, data))


def test_planned_below_installed_rejected(tmp_path, root):
    data = _raw(root)
    data["sites"]["sin1"]["clusters"]["train-a"]["scalable_units_planned"] = 0
    with pytest.raises(config.ConfigError, match="scalable_units_planned"):
        config.load(_write(tmp_path, data))


def test_mig_nodes_cannot_exceed_nodes(tmp_path, root):
    data = _raw(root)
    data["sites"]["maa1"]["clusters"]["infer-b"]["mig_nodes"] = 9
    with pytest.raises(config.ConfigError, match="mig_nodes"):
        config.load(_write(tmp_path, data))


def test_bad_role_rejected(tmp_path, root):
    data = _raw(root)
    data["sites"]["maa1"]["clusters"]["infer-b"]["role"] = "gaming"
    with pytest.raises(config.ConfigError, match="role"):
        config.load(_write(tmp_path, data))
