"""Pydantic v2 rule plugin for py-lint."""

from __future__ import annotations

import ast
from pathlib import Path

from py_lint.config import Config, LayerRule
from py_lint.models import Finding
from py_lint.plugins import API_VERSION

from py_lint_pydantic.rules import check_file


class PydanticPlugin:
    """py-lint RulePlugin for Pydantic v2 correctness, security, and boundary hygiene."""

    name: str = "pydantic"
    api_version: int = API_VERSION
    default_error_rules: frozenset[str] = frozenset({"PYD001", "PYD003"})
    default_warning_rules: frozenset[str] = frozenset({"PYD002", "PYD004", "PYD005", "PYD006"})
    default_layers: tuple[LayerRule, ...] = ()

    def check_file(
        self,
        path: Path,
        source: str,
        tree: ast.Module,
        config: Config,
    ) -> list[Finding]:
        """Run all Pydantic v2 single-file rules."""
        return check_file(path, source, tree, config)

    def check_project(
        self,
        files: dict[Path, tuple[str, ast.Module]],
        config: Config,
    ) -> list[Finding]:
        """No cross-file Pydantic rules yet."""
        del files, config
        return []


__all__ = ["PydanticPlugin"]
