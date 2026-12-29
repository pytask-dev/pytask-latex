"""Contains compilation steps for compiling a LaTeX document.

Each compilation step must have the following signature:

.. code-block::

    def compilation_step(path_to_tex: Path, path_to_document: Path):
        ...

A compilation step constructor must yield a function with this signature.

"""

from __future__ import annotations

import logging
import shlex
import subprocess
from contextlib import suppress
from typing import TYPE_CHECKING
from typing import Any

from pytask_latex.utils import to_list

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

logger = logging.getLogger(__name__)


def latexmk(
    options: str | list[str] | tuple[str, ...] = (
        "--pdf",
        "--interaction=nonstopmode",
        "--synctex=1",
        "--cd",
    ),
) -> Callable[..., Any]:
    """Compilation step that calls latexmk."""
    options = [str(i) for i in to_list(options)]

    def run_latexmk(path_to_tex: Path, path_to_document: Path) -> None:
        job_name_opt = [f"--jobname={path_to_document.stem}"]
        out_dir_opt = [f"--output-directory={path_to_document.parent.as_posix()}"]
        cmd = ["latexmk", *options, *job_name_opt, *out_dir_opt, path_to_tex.as_posix()]
        command = shlex.join(cmd)
        logger.info("Running latexmk command: %s", command)
        try:
            subprocess.run(cmd, check=True)  # noqa: S603
        except subprocess.CalledProcessError as error:
            msg = (
                f"{path_to_tex.name} failed with exit code {error.returncode}.\n\n"
                f"Command:\n{command}\n\n"
                f"Document: {path_to_document.as_posix()}"
            )
            # A failed lookup must not hide the original compiler error.
            with suppress(OSError):
                msg += _get_auxiliary_file_hint(path_to_tex, path_to_document)
            raise RuntimeError(msg) from error

    return run_latexmk


def _get_auxiliary_file_hint(path_to_tex: Path, path_to_document: Path) -> str:
    """Identify possible leftovers from compiling in the source directory."""
    source = path_to_tex.parent
    if source.resolve() == path_to_document.parent.resolve():
        return ""

    # Editors normally use the script name, but we pass the output stem as jobname.
    candidates = (
        source / f"{stem}{suffix}"
        for stem in sorted({path_to_tex.stem, path_to_document.stem})
        for suffix in (".aux", ".fdb_latexmk", ".fls", ".toc")
    )
    files = [path.name for path in candidates if path.is_file()]
    if not files:
        return ""

    return (
        f"\n\nAuxiliary files in the source directory {source} ({', '.join(files)}) "
        "can interfere with compilation into a separate directory. If they are "
        "from an earlier build, move them aside and try again."
    )
