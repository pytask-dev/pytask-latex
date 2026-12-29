"""Configure pytask."""

from __future__ import annotations

from pytask import Config
from pytask import ConfigSchema
from pytask import Option
from pytask import hookimpl

INFER_DEPENDENCIES = Option[bool](
    "plugins.latex.infer_dependencies",
    default=True,
    type=bool,
    help="Infer LaTeX dependencies with latex-dependency-scanner.",
    aliases=("infer_latex_dependencies",),
)


@hookimpl
def pytask_config_schema(schema: ConfigSchema) -> None:
    """Register typed configuration options for pytask-latex."""
    schema.register(INFER_DEPENDENCIES)


@hookimpl
def pytask_parse_config(config: Config) -> None:
    """Register the latex marker in the configuration."""
    config["markers"]["latex"] = "Tasks which compile LaTeX documents."
