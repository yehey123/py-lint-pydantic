"""Pydantic v2 AST rules (PYD001–PYD006)."""

from __future__ import annotations

import ast
from pathlib import Path

from py_lint.config import Config, matches_any_glob
from py_lint.models import Finding, Severity

_PYDANTIC_BASES: frozenset[str] = frozenset({"BaseModel", "BaseSettings"})
_V1_DECORATORS: frozenset[str] = frozenset({"validator", "root_validator"})
_V1_METHODS: frozenset[str] = frozenset({"parse_obj", "parse_raw", "from_orm"})
_SECRET_FIELD_TOKENS: tuple[str, ...] = (
    "api_key",
    "secret",
    "private_key",
    "client_secret",
    "access_token",
)


def _base_name(expr: ast.expr) -> str | None:
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute):
        return expr.attr
    return None


def _is_pydantic_class(cls: ast.ClassDef) -> bool:
    return any(_base_name(base) in _PYDANTIC_BASES for base in cls.bases)


def _imports_pydantic(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(
            a.name.split(".")[0] in {"pydantic", "pydantic_settings"} for a in node.names
        ):
            return True
        if (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.split(".")[0] in {"pydantic", "pydantic_settings"}
        ):
            return True
    return False


def _decorator_name(dec: ast.expr) -> str | None:
    target: ast.expr = dec.func if isinstance(dec, ast.Call) else dec
    return _base_name(target)


def _annotation_contains_name(ann: ast.expr, names: frozenset[str]) -> bool:
    return any(isinstance(n, ast.Name) and n.id in names for n in ast.walk(ann))


def _check_class_pyd001(path: Path, cls: ast.ClassDef, severity: Severity) -> list[Finding]:
    """Flag deprecated Pydantic v1 `class Config:` and `@validator`/`@root_validator`."""
    findings: list[Finding] = []
    for stmt in cls.body:
        if isinstance(stmt, ast.ClassDef) and stmt.name == "Config":
            findings.append(
                Finding(
                    rule="PYD001",
                    severity=severity,
                    path=path,
                    line=stmt.lineno,
                    col=stmt.col_offset,
                    message=(
                        f"{cls.name}.Config uses deprecated Pydantic v1 syntax; "
                        "use `model_config = ConfigDict(...)`"
                    ),
                )
            )
        elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for dec in stmt.decorator_list:
                dec_name: str | None = _decorator_name(dec)
                if dec_name in _V1_DECORATORS:
                    findings.append(
                        Finding(
                            rule="PYD001",
                            severity=severity,
                            path=path,
                            line=dec.lineno,
                            col=dec.col_offset,
                            message=(
                                f"`@{dec_name}` is deprecated Pydantic v1 API; "
                                "use `@field_validator` or `@model_validator`"
                            ),
                        )
                    )
    return findings


def _check_v1_calls(path: Path, tree: ast.Module, severity: Severity) -> list[Finding]:
    return [
        Finding(
            rule="PYD001",
            severity=severity,
            path=path,
            line=node.lineno,
            col=node.col_offset,
            message=(
                f"`.{node.func.attr}()` is deprecated Pydantic v1 API; "
                "use `.model_validate()` / `.model_validate_json()`"
            ),
        )
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in _V1_METHODS
    ]


def _check_class_fields(
    path: Path,
    cls: ast.ClassDef,
    sev_002: Severity | None,
    sev_003: Severity | None,
    sev_005: Severity | None,
) -> list[Finding]:
    findings: list[Finding] = []
    for stmt in cls.body:
        if not (isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name)):
            continue
        field_name: str = stmt.target.id
        if (
            sev_002 is not None
            and any(tok in field_name.lower() for tok in _SECRET_FIELD_TOKENS)
            and _annotation_contains_name(stmt.annotation, frozenset({"str"}))
            and not _annotation_contains_name(stmt.annotation, frozenset({"SecretStr"}))
        ):
            findings.append(
                Finding(
                    rule="PYD002",
                    severity=sev_002,
                    path=path,
                    line=stmt.lineno,
                    col=stmt.col_offset,
                    message=(
                        f"{cls.name}.{field_name} stores secret as plain `str`; "
                        "consider `pydantic.SecretStr`"
                    ),
                )
            )
        if sev_003 is not None and isinstance(stmt.value, (ast.List, ast.Dict, ast.Set)):
            findings.append(
                Finding(
                    rule="PYD003",
                    severity=sev_003,
                    path=path,
                    line=stmt.lineno,
                    col=stmt.col_offset,
                    message=(
                        f"{cls.name}.{field_name} uses mutable literal default; "
                        "use `Field(default_factory=...)`"
                    ),
                )
            )
        if sev_005 is not None and _annotation_contains_name(stmt.annotation, frozenset({"Any"})):
            findings.append(
                Finding(
                    rule="PYD005",
                    severity=sev_005,
                    path=path,
                    line=stmt.lineno,
                    col=stmt.col_offset,
                    message=(
                        f"{cls.name}.{field_name} uses `Any` in Pydantic schema; "
                        "define a typed sub-model or TypedDict"
                    ),
                )
            )
    return findings


def _check_class_pyd006(path: Path, cls: ast.ClassDef, severity: Severity) -> list[Finding]:
    return [
        Finding(
            rule="PYD006",
            severity=severity,
            path=path,
            line=stmt.lineno,
            col=stmt.col_offset,
            message=(
                f"{cls.name}.__init__() overrides Pydantic initialization; "
                "prefer `@model_validator`"
            ),
        )
        for stmt in cls.body
        if isinstance(stmt, ast.FunctionDef) and stmt.name == "__init__"
    ]


def check_file(path: Path, source: str, tree: ast.Module, config: Config) -> list[Finding]:
    """Run all Pydantic v2 AST rules."""
    del source
    if matches_any_glob(path, config.test_globs) or not _imports_pydantic(tree):
        return []

    findings: list[Finding] = []
    sev_001: Severity | None = config.severity_for("PYD001")
    sev_002: Severity | None = config.severity_for("PYD002")
    sev_003: Severity | None = config.severity_for("PYD003")
    sev_004: Severity | None = config.severity_for("PYD004")
    sev_005: Severity | None = config.severity_for("PYD005")
    sev_006: Severity | None = config.severity_for("PYD006")

    if sev_001 is not None:
        findings.extend(_check_v1_calls(path, tree, sev_001))

    in_service: bool = matches_any_glob(path, config.service_globs)
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef) or not _is_pydantic_class(node):
            continue
        if sev_001 is not None:
            findings.extend(_check_class_pyd001(path, node, sev_001))
        findings.extend(_check_class_fields(path, node, sev_002, sev_003, sev_005))
        if sev_004 is not None and in_service:
            findings.append(
                Finding(
                    rule="PYD004",
                    severity=sev_004,
                    path=path,
                    line=node.lineno,
                    col=node.col_offset,
                    message=(
                        f"Pydantic model `{node.name}` defined in domain/service layer; "
                        "prefer `@dataclass` internally and keep Pydantic at boundaries"
                    ),
                )
            )
        if sev_006 is not None:
            findings.extend(_check_class_pyd006(path, node, sev_006))

    return findings
