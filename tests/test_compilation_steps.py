from __future__ import annotations

import logging
import re
import shlex
import subprocess
import sys
import textwrap
from unittest.mock import Mock

import pytest
from pytask import ExitCode
from pytask import cli
from pytask import console

from pytask_latex import compilation_steps
from pytask_latex.collect import compile_latex_document

_STDERR_MARKER = "LATEXMK-STDERR-MARKER"
_OPTIONS = ["--pdf", "--interaction=nonstopmode", "--label", "value with spaces"]


def test_run_latexmk_logs_command_without_stdout(tmp_path, monkeypatch, caplog, capsys):
    project = tmp_path / "project with spaces"
    path_to_tex = project / "document.tex"
    path_to_document = project / "build output" / "out.pdf"
    run = Mock(return_value=subprocess.CompletedProcess([], 0))
    monkeypatch.setattr("pytask_latex.compilation_steps.subprocess.run", run)
    step = compilation_steps.latexmk(_OPTIONS)

    with caplog.at_level(logging.INFO, logger="pytask_latex.compilation_steps"):
        step(path_to_tex=path_to_tex, path_to_document=path_to_document)

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
    run.assert_called_once()
    expected_cmd = [
        "latexmk",
        *_OPTIONS,
        "--jobname=out",
        f"--output-directory={path_to_document.parent.as_posix()}",
        path_to_tex.as_posix(),
    ]
    assert run.call_args.args[0] == expected_cmd
    assert run.call_args.kwargs["check"] is True

    records = [
        record
        for record in caplog.records
        if record.name == "pytask_latex.compilation_steps"
    ]
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    expected_command = shlex.join(expected_cmd)
    assert "'value with spaces'" in expected_command
    assert records[0].getMessage() == f"Running latexmk command: {expected_command}"


def test_run_latexmk_wraps_called_process_error(tmp_path, monkeypatch, caplog, capsys):
    project = tmp_path / "nested project with spaces"
    path_to_tex = project / "document.tex"
    path_to_document = project / "out dir" / "out.pdf"
    raised = []
    calls = []

    def fake_run(cmd, **kwargs):
        assert kwargs == {"check": True}
        calls.append(cmd)
        error = subprocess.CalledProcessError(returncode=2, cmd=cmd)
        raised.append(error)
        raise error

    monkeypatch.setattr("pytask_latex.compilation_steps.subprocess.run", fake_run)
    step = compilation_steps.latexmk(_OPTIONS)

    with (
        caplog.at_level(logging.INFO, logger="pytask_latex.compilation_steps"),
        pytest.raises(RuntimeError) as exc_info,
    ):
        step(path_to_tex=path_to_tex, path_to_document=path_to_document)

    expected_cmd = [
        "latexmk",
        *_OPTIONS,
        "--jobname=out",
        f"--output-directory={path_to_document.parent.as_posix()}",
        path_to_tex.as_posix(),
    ]
    expected_command = shlex.join(expected_cmd)
    expected_message = (
        "document.tex failed with exit code 2.\n\n"
        f"Command:\n{expected_command}\n\n"
        f"Document: {path_to_document.as_posix()}"
    )
    assert len(calls) == 1
    assert calls[0] == expected_cmd
    assert str(exc_info.value) == expected_message

    error = raised[0]
    assert exc_info.value.__cause__ is error
    assert error.returncode == 2  # noqa: PLR2004
    assert error.stdout is None
    assert error.stderr is None
    assert error.cmd is calls[0]
    assert error.cmd == expected_cmd

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
    records = [
        record
        for record in caplog.records
        if record.name == "pytask_latex.compilation_steps"
    ]
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    assert records[0].getMessage() == f"Running latexmk command: {expected_command}"


def test_compile_latex_document_preserves_latexmk_context(tmp_path, monkeypatch):
    path_to_tex = tmp_path / "document.tex"
    path_to_document = tmp_path / "out" / "document.pdf"
    error = subprocess.CalledProcessError(returncode=3, cmd=["latexmk"])
    monkeypatch.setattr(
        "pytask_latex.compilation_steps.subprocess.run",
        Mock(side_effect=error),
    )
    step = compilation_steps.latexmk()

    with pytest.raises(RuntimeError) as exc_info:
        compile_latex_document(
            _compilation_steps=[step],
            _path_to_tex=path_to_tex,
            _path_to_document=path_to_document,
        )

    message = str(exc_info.value)
    assert message.startswith(
        "document.tex failed with exit code 3.\n\nCommand:\nlatexmk "
    )
    assert path_to_tex.as_posix() in message
    assert f"\n\nDocument: {path_to_document.as_posix()}" in message
    assert "Compilation step" not in message
    assert exc_info.value.__cause__ is error


@pytest.mark.parametrize(
    ("script", "document", "expected"),
    [
        ("paper.tex", "bld/paper.pdf", ["paper.aux", "paper.fls", "paper.toc"]),
        (
            "paper.tex",
            "bld/final.pdf",
            ["final.fdb_latexmk", "paper.aux", "paper.fls", "paper.toc"],
        ),
        ("paper.tex", "paper.pdf", []),
        ("unrelated.tex", "bld/unrelated.pdf", []),
    ],
)
def test_latexmk_auxiliary_files_on_failure(
    tmp_path, monkeypatch, script, document, expected
):
    files = [
        "paper.aux",
        "paper.fls",
        "paper.toc",
        "final.fdb_latexmk",
        "other.aux",
        "paper.bbl",
    ]
    for name in files:
        (tmp_path / name).touch()

    error = subprocess.CalledProcessError(returncode=1, cmd=["latexmk"])
    monkeypatch.setattr(
        "pytask_latex.compilation_steps.subprocess.run", Mock(side_effect=error)
    )
    with pytest.raises(RuntimeError, match="failed with exit code 1") as exc_info:
        compile_latex_document(
            [compilation_steps.latexmk()], tmp_path / script, tmp_path / document
        )

    assert exc_info.value.__cause__ is error
    message = str(exc_info.value)
    assert ("move them aside" in message) == bool(expected)
    for name in files:
        assert (name in message) == (name in expected)
        assert (tmp_path / name).is_file()


def _build_cli_options():
    command = cli.commands.get("build")
    if command is None:
        return set()
    return {opt for param in command.params for opt in param.opts}


def _has_tb_option():
    return "--tb" in _build_cli_options()


def _prepare_failing_latex_project(tmp_path, monkeypatch, returncode=2):
    project = (
        tmp_path
        / "very_long_project_directory"
        / "nested disposable path with spaces"
        / "project"
    )
    project.mkdir(parents=True)
    project.joinpath("document.tex").write_text("\\documentclass{article}")
    task_source = """
    from pathlib import Path

    import pytask
    from pytask_latex import compilation_steps

    @pytask.mark.latex(
        script=Path("document.tex"),
        document=Path("out/document.pdf"),
        compilation_steps=compilation_steps.latexmk(
            [
                "--pdf",
                "--interaction=nonstopmode",
                "--label",
                "value with spaces",
            ]
        ),
    )
    def task_compile_document():
        pass
    """
    project.joinpath("task_dummy.py").write_text(textwrap.dedent(task_source))
    monkeypatch.setattr(
        "pytask_latex.execute.shutil.which",
        lambda x: "latexmk",  # noqa: ARG005
    )
    calls = []

    def fake_run(cmd, **kwargs):
        assert kwargs == {"check": True}
        calls.append(list(cmd))
        sys.stderr.write(f"{_STDERR_MARKER}\n")
        raise subprocess.CalledProcessError(returncode=returncode, cmd=cmd)

    monkeypatch.setattr("pytask_latex.compilation_steps.subprocess.run", fake_run)
    return project, calls


@pytest.mark.skipif(not _has_tb_option(), reason="pytask does not support --tb.")
@pytest.mark.parametrize("width", [80, 160])
def test_cli_failure_w_tb_line(runner, tmp_path, monkeypatch, width):
    project, _ = _prepare_failing_latex_project(tmp_path, monkeypatch)
    monkeypatch.setattr(console, "width", width)

    result = runner.invoke(cli, [project.as_posix(), "--tb=line"])

    assert result.exit_code == ExitCode.FAILED
    output = result.output
    failure_lines = [
        line
        for line in output.splitlines()
        if "document.tex" in line and "failed with exit code 2" in line
    ]
    assert len(failure_lines) == 1
    assert "RuntimeError: document.tex failed with exit code 2." in failure_lines[0]
    for unexpected in (
        "Command:",
        "Document:",
        "latexmk",
        "--pdf",
        "--interaction=nonstopmode",
        "--label",
        "value with spaces",
        "--jobname",
        "--output-directory",
        project.as_posix(),
        _STDERR_MARKER,
        "Captured",
    ):
        assert unexpected not in output


@pytest.mark.skipif(not _has_tb_option(), reason="pytask does not support --tb.")
def test_cli_failure_w_tb_auto(runner, tmp_path, monkeypatch):
    project, calls = _prepare_failing_latex_project(tmp_path, monkeypatch)
    monkeypatch.setattr(console, "width", 80)

    result = runner.invoke(cli, [project.as_posix(), "--tb=auto"])

    assert result.exit_code == ExitCode.FAILED
    output = result.output
    normalized = re.sub(r"[\s│]+", "", output)
    path_to_tex = project / "document.tex"
    path_to_document = project / "out" / "document.pdf"
    expected_cmd = [
        "latexmk",
        "--pdf",
        "--interaction=nonstopmode",
        "--label",
        "value with spaces",
        "--jobname=document",
        f"--output-directory={path_to_document.parent.as_posix()}",
        path_to_tex.as_posix(),
    ]
    expected_formatted = shlex.join(expected_cmd)
    expected_normalized = re.sub(r"[\s│]+", "", expected_formatted)
    expected_document = re.sub(
        r"[\s│]+", "", f"Document: {path_to_document.as_posix()}"
    )
    expected_first_line = re.sub(r"[\s│]+", "", "document.tex failed with exit code 2.")

    assert len(calls) == 1
    assert calls[0] == expected_cmd
    assert "Command:" in output
    first_line_index = normalized.index(expected_first_line)
    command_index = normalized.index(expected_normalized)
    document_index = normalized.index(expected_document)
    assert first_line_index < command_index < document_index
    assert "CalledProcessError" in output
    expected_log = re.sub(
        r"[\s│]+", "", f"Running latexmk command: {expected_formatted}"
    )
    assert expected_log not in normalized
    assert "Captured log" not in output
    assert _STDERR_MARKER in output
    assert "Captured stderr" in output
