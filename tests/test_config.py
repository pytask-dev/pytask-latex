from __future__ import annotations

import json
import textwrap
import tomllib
import warnings
from typing import cast

import pytest
from pytask import ExitCode
from pytask import LegacyConfigDict
from pytask import OptionKey
from pytask import PytaskWarning
from pytask import build
from pytask import cli


def test_marker_is_configured(tmp_path):
    session = build(paths=tmp_path)
    assert "latex" in session.config["markers"]


def test_default_configuration(tmp_path):
    session = build(paths=tmp_path)

    assert session.exit_code == ExitCode.OK
    assert session.config["plugins.latex.infer_dependencies"] is True
    config = cast("LegacyConfigDict", session.config)
    view = config.for_plugin("latex")
    handle = OptionKey("infer_dependencies", namespace="latex")
    assert handle == "plugins.latex.infer_dependencies"
    assert view.get_value(handle) is True
    origin = config.get_origin("plugins.latex.infer_dependencies")
    assert origin is not None
    assert origin.layer == "default"


def test_canonical_config_file(tmp_path):
    tmp_path.joinpath("pyproject.toml").write_text(
        textwrap.dedent(
            """
            [tool.pytask.plugins.latex]
            infer_dependencies = false
            """
        )
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error", PytaskWarning)
        session = build(paths=tmp_path)

    assert session.exit_code == ExitCode.OK
    assert session.config["plugins.latex.infer_dependencies"] is False
    origin = cast("LegacyConfigDict", session.config).get_origin(
        "plugins.latex.infer_dependencies"
    )
    assert origin is not None
    assert origin.layer == "file"


@pytest.mark.parametrize("table", ["[tool.pytask]", "[tool.pytask.ini_options]"])
def test_legacy_flat_key_warns_deprecation(tmp_path, table):
    tmp_path.joinpath("pyproject.toml").write_text(
        textwrap.dedent(
            f"""
            {table}
            infer_latex_dependencies = false
            """
        )
    )

    with pytest.warns(PytaskWarning) as records:
        session = build(paths=tmp_path)

    assert session.exit_code == ExitCode.OK
    assert session.config["plugins.latex.infer_dependencies"] is False
    assert session.config["infer_latex_dependencies"] is False
    messages = [str(record.message) for record in records]
    assert any("plugins.latex.infer_dependencies" in message for message in messages)


def test_invalid_config_value_is_rejected(tmp_path, runner):
    (tmp_path / "task_x.py").write_text("def task_x(): pass\n")
    tmp_path.joinpath("pyproject.toml").write_text(
        textwrap.dedent(
            """
            [tool.pytask.plugins.latex]
            infer_dependencies = "maybe"
            """
        )
    )

    result = runner.invoke(cli, [str(tmp_path)])
    assert result.exit_code == ExitCode.CONFIGURATION_FAILED
    assert "plugins.latex.infer_dependencies" in result.output


def test_override_canonical_value_and_origin(tmp_path, runner):
    (tmp_path / "task_x.py").write_text("def task_x(): pass\n")

    result = runner.invoke(
        cli,
        [
            "config",
            "show",
            "plugins.latex.infer_dependencies",
            "-O",
            "plugins.latex.infer_dependencies=false",
            "--origin",
            "--format",
            "json",
        ],
    )
    assert result.exit_code == ExitCode.OK, result.output
    entries = json.loads(result.output)["values"]
    assert [entry["key"] for entry in entries] == ["plugins.latex.infer_dependencies"]
    assert entries[0]["value"] is False
    assert entries[0]["origin"].startswith("override:")


def test_programmatic_canonical_and_legacy_values(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error", PytaskWarning)
        session = build(
            paths=tmp_path,
            **{"plugins.latex.infer_dependencies": False},
        )

    assert session.exit_code == ExitCode.OK
    assert session.config["plugins.latex.infer_dependencies"] is False

    with pytest.warns(PytaskWarning, match="plugins.latex.infer_dependencies"):
        legacy_session = build(paths=tmp_path, infer_latex_dependencies=False)

    assert legacy_session.exit_code == ExitCode.OK
    assert legacy_session.config["plugins.latex.infer_dependencies"] is False
    assert legacy_session.config["infer_latex_dependencies"] is False


def test_describe_latex_plugin_options(runner):
    result = runner.invoke(
        cli,
        ["config", "describe", "--plugin", "latex", "--format", "json"],
    )
    assert result.exit_code == ExitCode.OK, result.output
    options = {option["key"]: option for option in json.loads(result.output)["options"]}
    assert set(options) == {"plugins.latex.infer_dependencies"}
    option = options["plugins.latex.infer_dependencies"]
    assert option["default"] is True
    assert option["commands"] == ["*"]
    assert option["cli_option"] is None
    assert option["aliases"] == ["infer_latex_dependencies"]
    assert option["plugin"] == "latex"


def test_config_migrate_moves_latex_option_into_plugin_table(tmp_path, runner):
    path = tmp_path / "pyproject.toml"
    path.write_text(
        textwrap.dedent(
            """
            [tool.pytask.ini_options]
            infer_latex_dependencies = false
            """
        ),
        encoding="utf-8",
    )

    result = runner.invoke(cli, ["config", "migrate", "-c", str(path)])
    assert result.exit_code == ExitCode.OK, result.output

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    pytask = data["tool"]["pytask"]
    assert "ini_options" not in pytask
    assert "infer_latex_dependencies" not in pytask
    assert pytask["plugins"]["latex"] == {"infer_dependencies": False}

    build_result = runner.invoke(cli, [str(tmp_path), "-c", str(path)])
    assert build_result.exit_code == ExitCode.OK, build_result.output

    second = runner.invoke(cli, ["config", "migrate", "-c", str(path)])
    assert second.exit_code == ExitCode.OK, second.output
    assert "Nothing to migrate." in second.output
