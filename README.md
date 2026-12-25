# py-lint-pydantic

`py-lint` plugin enforcing **Pydantic v2** correctness, secret hygiene, and domain-boundary discipline.

Registers automatically via entry point `py_lint.plugins` (`pydantic = "py_lint_pydantic:PydanticPlugin"`).

## Rules
- **Errors:**
  - `PYD001` — Deprecated Pydantic v1 APIs (`class Config:`, `@validator`, `@root_validator`, `.parse_obj()`, `.from_orm()`).
  - `PYD003` — Mutable default literals (`[]`, `{}`, `set()`) on `BaseModel` fields (use `Field(default_factory=...)`).
- **Warnings:**
  - `PYD002` — Secret/API-key/token fields typed as plain `str` instead of `SecretStr`.
  - `PYD004` — Pydantic `BaseModel` defined inside `domain/` or `services/` layer (prefer `@dataclass` internally).
  - `PYD005` — Unvalidated `Any` fields in Pydantic schemas.
  - `PYD006` — Custom `__init__` override on a `BaseModel` subclass (prefer `@model_validator`).
