"""Pydantic v2 when installed (production); otherwise a minimal stand-in so the agent logic can be unit-tested
in environments without Pydantic. The stand-in supports only what app/schemas uses:
str/int/float/bool/list[...]/dict/Optional/Literal/nested models, defaults, Field(default_factory=...)."""
from __future__ import annotations

try:  # pragma: no cover - real path
    from pydantic import BaseModel, Field, ValidationError  # noqa: F401
    USING_PYDANTIC = True
except Exception:  # fallback
    USING_PYDANTIC = False
    import json
    import typing
    from typing import Any, get_args, get_origin

    class ValidationError(ValueError):
        pass

    class _FieldInfo:
        def __init__(self, default=..., default_factory=None):
            self.default, self.default_factory = default, default_factory

    def Field(default=..., default_factory=None, **_):  # noqa: N802
        return _FieldInfo(default, default_factory)

    def _coerce(tp, v, path):
        origin, args = get_origin(tp), get_args(tp)
        if tp is Any:
            return v
        if origin is typing.Union or str(origin) == "<class 'types.UnionType'>":
            if v is None and type(None) in args:
                return None
            for a in args:
                if a is type(None):
                    continue
                try:
                    return _coerce(a, v, path)
                except ValidationError:
                    pass
            raise ValidationError(f"{path}: no union member matched")
        if origin is typing.Literal:
            if v not in args:
                raise ValidationError(f"{path}: {v!r} not in {args}")
            return v
        if origin is list:
            if not isinstance(v, list):
                raise ValidationError(f"{path}: expected list")
            return [_coerce(args[0], x, f"{path}[]") for x in v]
        if origin is dict:
            if not isinstance(v, dict):
                raise ValidationError(f"{path}: expected dict")
            return dict(v)
        if isinstance(tp, type) and issubclass(tp, BaseModel):
            if isinstance(v, tp):
                return v
            if not isinstance(v, dict):
                raise ValidationError(f"{path}: expected object")
            return tp.model_validate(v)
        if tp is bool:
            if isinstance(v, bool):
                return v
            raise ValidationError(f"{path}: expected bool")
        if tp in (int, float):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValidationError(f"{path}: expected number")
            return tp(v)
        if tp is str:
            if not isinstance(v, str):
                raise ValidationError(f"{path}: expected str")
            return v
        return v

    class BaseModel:
        def __init__(self, **kw):
            hints = typing.get_type_hints(type(self))
            for name, tp in hints.items():
                if name.startswith("_"):
                    continue
                default = getattr(type(self), name, ...)
                if name in kw:
                    val = _coerce(tp, kw[name], name)
                elif isinstance(default, _FieldInfo):
                    if default.default_factory is not None:
                        val = default.default_factory()
                    elif default.default is not ...:
                        val = default.default
                    else:
                        raise ValidationError(f"{name}: field required")
                elif default is not ...:
                    val = default
                else:
                    raise ValidationError(f"{name}: field required")
                setattr(self, name, val)

        @classmethod
        def model_validate(cls, data):
            if not isinstance(data, dict):
                raise ValidationError("expected object")
            return cls(**data)

        @classmethod
        def model_validate_json(cls, text):
            try:
                return cls.model_validate(json.loads(text))
            except json.JSONDecodeError as exc:
                raise ValidationError(str(exc))

        def model_dump(self) -> dict:
            def dump(v):
                if isinstance(v, BaseModel):
                    return v.model_dump()
                if isinstance(v, list):
                    return [dump(x) for x in v]
                return v
            return {k: dump(v) for k, v in self.__dict__.items()}
