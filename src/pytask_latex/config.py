"""Configure pytask."""

from __future__ import annotations

from pytask import ConfigSchema
from pytask import LegacyConfigDict
from pytask import OptionKey
from pytask import hookimpl

INFER_DEPENDENCIES: OptionKey[bool] = OptionKey("infer_dependencies", namespace="latex")


@hookimpl
def pytask_config_schema(schema: ConfigSchema) -> None:
    """Register typed configuration options for pytask-latex."""
    plugin_schema = schema.for_plugin("latex")
    plugin_schema.add_option(
        "infer_dependencies",
        default=True,
        type=bool,
        help="Infer LaTeX dependencies with latex-dependency-scanner.",
        aliases=("infer_latex_dependencies",),
    )


@hookimpl
def pytask_parse_config(config: LegacyConfigDict) -> None:
    """Register the latex marker in the configuration."""
    config["markers"]["latex"] = "Tasks which compile LaTeX documents."
