from __future__ import annotations

import logging
import subprocess
from unittest.mock import Mock

import pytest

from pytask_latex import compilation_steps
from pytask_latex.collect import compile_latex_document


def test_run_latexmk_logs_command_without_stdout(tmp_path, monkeypatch, caplog, capsys):
    path_to_tex = tmp_path / "document.tex"
    path_to_document = tmp_path / "bld" / "out.pdf"
    run = Mock(return_value=subprocess.CompletedProcess([], 0))
    monkeypatch.setattr("pytask_latex.compilation_steps.subprocess.run", run)
    step = compilation_steps.latexmk()

    with caplog.at_level(logging.INFO, logger="pytask_latex.compilation_steps"):
        step(path_to_tex=path_to_tex, path_to_document=path_to_document)

    captured = capsys.readouterr()
    assert captured.out == ""
    run.assert_called_once()
    cmd = run.call_args.args[0]
    assert run.call_args.kwargs["check"] is True
    assert cmd[0] == "latexmk"
    assert path_to_tex.as_posix() in cmd
    assert f"--jobname={path_to_document.stem}" in cmd
    assert f"--output-directory={path_to_document.parent.as_posix()}" in cmd

    records = [
        record
        for record in caplog.records
        if record.name == "pytask_latex.compilation_steps"
    ]
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    log_message = records[0].getMessage()
    assert "latexmk" in log_message
    assert path_to_tex.as_posix() in log_message


def test_run_latexmk_wraps_called_process_error(tmp_path, monkeypatch):
    path_to_tex = tmp_path / "document.tex"
    path_to_document = tmp_path / "bld" / "out.pdf"
    cmd = ["latexmk", path_to_tex.as_posix()]
    error = subprocess.CalledProcessError(returncode=2, cmd=cmd)
    monkeypatch.setattr(
        "pytask_latex.compilation_steps.subprocess.run",
        Mock(side_effect=error),
    )
    step = compilation_steps.latexmk()

    with pytest.raises(RuntimeError) as exc_info:
        step(path_to_tex=path_to_tex, path_to_document=path_to_document)

    message = str(exc_info.value)
    assert "latexmk" in message
    assert path_to_tex.as_posix() in message
    assert path_to_document.as_posix() in message
    assert "exit code 2" in message
    assert exc_info.value.__cause__ is error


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
    assert "latexmk" in message
    assert path_to_tex.as_posix() in message
    assert path_to_document.as_posix() in message
    assert "exit code 3" in message
    assert "Compilation step" not in message
    assert exc_info.value.__cause__ is error
