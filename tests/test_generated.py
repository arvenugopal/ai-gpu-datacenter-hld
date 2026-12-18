from aidc import cli, render


def test_generated_files_are_current(design, root):
    stale = cli._drift(design, root)
    assert stale == [], f"run `aidc gen` and commit: {stale}"


def test_slurm_node_line(design):
    text = render.slurm_nodes(design)
    assert "NodeName=sin1-dgx[001-031]" in text
    assert "Gres=gpu:b200:8" in text
    assert "CPUs=224" in text


def test_topology_has_su_and_spine(design):
    text = render.slurm_topology(design)
    assert "SwitchName=train-a-su1 Nodes=sin1-dgx[001-031]" in text
    assert "SwitchName=train-a-spine Switches=train-a-su1" in text


def test_cli_check_exit_code(capsys):
    assert cli.main(["check"]) == 0
    assert "FAIL" not in capsys.readouterr().out


def test_every_figure_is_valid_svg(design):
    import xml.etree.ElementTree as ET

    from aidc import drawings

    assert len(drawings.ALL_FIGURES) == 26
    for rel, fn in drawings.ALL_FIGURES.items():
        root = ET.fromstring(fn(design))
        assert root.tag.endswith("svg"), rel
        assert root.get("viewBox"), rel
