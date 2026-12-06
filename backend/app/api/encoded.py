from __future__ import annotations

import enum
import types
import typing
from functools import lru_cache
from typing import Any, Callable

from fastapi import Response
from fastapi.responses import JSONResponse
from pydantic import VERSION, BaseModel

from app.paths.names import file_name
from app.utils._pydantic_compat import FileName

_V1 = VERSION.startswith("1.")
_MISSING = object()
Convert = Callable[[Any], Any]


def _same(value: Any) -> Any:
    return value


def _text(value: Any) -> Any:
    return value.value if isinstance(value, enum.Enum) else value


def _optional(convert: Convert) -> Convert:
    return lambda value: None if value is None else convert(value)


def _each(convert: Convert) -> Convert:
    return _same if convert is _same else lambda values: [convert(value) for value in values]


def _values(convert: Convert) -> Convert:
    return _same if convert is _same else lambda mapping: {key: convert(value) for key, value in mapping.items()}


SCALARS: dict[Any, Convert] = {Any: _same, str: _text, int: int, float: float, bool: bool, FileName: file_name}


def _converter(annotation: Any) -> Convert:
    if annotation in SCALARS:
        return SCALARS[annotation]
    origin, args = typing.get_origin(annotation), typing.get_args(annotation)
    if origin in (typing.Union, types.UnionType):
        inner = [arg for arg in args if arg is not type(None)]
        if len(inner) == 1:
            return _optional(_converter(inner[0]))
    elif origin is list:
        return _each(_converter(args[0]))
    elif origin is dict:
        return _values(_converter(args[1]))
    elif origin is typing.Literal:
        return _same
    elif isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return encoder(annotation)
    raise TypeError(f"unsupported response type: {annotation!r}")


def _fields(model: type[BaseModel]) -> list[tuple[str, Any, Convert]]:
    hints = typing.get_type_hints(model)
    declared = model.__fields__ if _V1 else model.model_fields
    fields = []
    for name, field in declared.items():
        required = field.required if _V1 else field.is_required()
        fields.append((name, _MISSING if required else field.default, _converter(hints[name])))
    return fields


def _open(model: type[BaseModel]) -> bool:
    extra = model.__config__.extra if _V1 else model.model_config.get("extra")
    return str(getattr(extra, "value", extra)) == "allow"


@lru_cache(maxsize=None)
def encoder(model: type[BaseModel]) -> Convert:
    """Function that writes an object or a dict exactly as the response model would."""
    fields, open_model = _fields(model), _open(model)
    names = {name for name, _, _ in fields}

    def encode(source: Any) -> dict:
        read = source.get if isinstance(source, dict) else lambda name, default: getattr(source, name, default)
        out = {}
        for name, default, convert in fields:
            value = read(name, default)
            if value is _MISSING:
                raise ValueError(f"missing {model.__name__}.{name}")
            out[name] = None if value is None else convert(value)
        if open_model and isinstance(source, dict):
            out.update((key, value) for key, value in source.items() if key not in names)
        return out

    return encode


@lru_cache(maxsize=None)
def _adapter(shape: Any) -> Any:
    from pydantic import TypeAdapter

    return TypeAdapter(shape)


def _json(model: type[BaseModel], content: Any) -> bytes:
    many = isinstance(content, list)
    if _V1:
        encode = encoder(model)
        return JSONResponse([encode(item) for item in content] if many else encode(content)).body
    adapter = _adapter(typing.List[model] if many else model)
    return adapter.dump_json(adapter.validate_python(content, from_attributes=True))


def encoded(model: type[BaseModel], content: Any, sub_response: Response | None = None) -> Response:
    """JSON response of an object or a list of objects shaped by `model`, keeping the headers of `sub_response`."""
    response = Response(_json(model, content), media_type="application/json")
    if sub_response is not None:
        response.headers.raw.extend(sub_response.headers.raw)
    return response
