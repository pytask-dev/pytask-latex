"""Configure pytask."""

from __future__ import annotations

from typing import Any

from pytask import hookimpl


@hookimpl
def pytask_config_schema(schema: Any) -> None:
    """Register typed configuration options for pytask-latex."""
    schema.add_option(
        "plugins.latex.infer_latex_dependencies",
        default=True,
        type=bool,
        help="Infer LaTeX dependencies with latex-dependency-scanner.",
        plugin="latex",
        aliases=("infer_latex_dependencies",),
        commands=("*",),
    )


@hookimpl
def pytask_parse_config(config: Any) -> None:
    """Register the latex marker in the configuration."""
    config["markers"]["latex"] = "Tasks which compile LaTeX documents."
    infer_latex_dependencies = config.for_plugin("latex").get_value(
        "infer_latex_dependencies"
    )
    config["infer_latex_dependencies"] = infer_latex_dependencies
