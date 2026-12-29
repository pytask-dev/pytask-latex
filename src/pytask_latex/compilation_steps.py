"""Contains compilation steps for compiling a LaTeX document.

Each compilation step must have the following signature:

.. code-block::

    def compilation_step(path_to_tex: Path, path_to_document: Path):
        ...

A compilation step constructor must yield a function with this signature.

"""

from __future__ import annotations

import logging
import subprocess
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
        logger.info("Running latexmk command: %s", " ".join(cmd))
        try:
            subprocess.run(cmd, check=True)  # noqa: S603
        except subprocess.CalledProcessError as error:
            msg = (
                f"latexmk failed with exit code {error.returncode} while compiling "
                f"script {path_to_tex.as_posix()} into document "
                f"{path_to_document.as_posix()} (job name '{path_to_document.stem}')."
            )
            raise RuntimeError(msg) from error

    return run_latexmk
