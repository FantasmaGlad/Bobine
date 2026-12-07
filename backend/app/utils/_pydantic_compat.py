"""Compatibilité Pydantic v1 (profil Android) / v2 (toutes les autres plateformes)."""

try:
    from pydantic import computed_field

    class _ComputedFieldsCompatMixin:
        pass

except ImportError:

    def computed_field(prop):
        prop.fget.__is_computed_field__ = True
        return prop

    class _ComputedFieldsCompatMixin:
        def dict(self, *args, **kwargs):
            data = super().dict(*args, **kwargs)
            for name in dir(type(self)):
                attr = getattr(type(self), name, None)
                if isinstance(attr, property) and getattr(attr.fget, "__is_computed_field__", False):
                    data[name] = getattr(self, name)
            return data


def list_max_items(limit: int, **kwargs):
    """`Field(...)` plafonnant la taille d'une LISTE, valable en Pydantic v1 comme en v2."""
    from pydantic import VERSION, Field

    if VERSION.startswith("1."):
        return Field(max_items=limit, **kwargs)
    return Field(max_length=limit, **kwargs)


from pydantic import VERSION as _PYDANTIC_VERSION, BaseModel, conint

from app.api.contract import ROW_ID_MAX, ROW_ID_MIN
from app.paths.names import file_name


def pattern_arg(pattern: str) -> dict[str, str]:
    """Argument de `Query` imposant un motif : `regex` avec FastAPI 0.99 (Android), `pattern` ensuite."""
    return {"regex" if _PYDANTIC_VERSION.startswith("1.") else "pattern": pattern}

if _PYDANTIC_VERSION.startswith("1."):

    class OrmModel(BaseModel):
        """Modèle lu depuis un objet SQLAlchemy."""

        class Config:
            orm_mode = True

else:
    from pydantic import ConfigDict

    class OrmModel(BaseModel):
        """Modèle lu depuis un objet SQLAlchemy."""

        model_config = ConfigDict(from_attributes=True)


if _PYDANTIC_VERSION.startswith("1."):

    class OpenModel(BaseModel):
        class Config:
            extra = "allow"

else:

    class OpenModel(BaseModel):
        model_config = ConfigDict(extra="allow")


if _PYDANTIC_VERSION.startswith("1."):

    class FileName(str):
        """Stored path answered as its file name only."""

        @classmethod
        def __get_validators__(cls):
            yield file_name

else:
    from typing import Annotated

    from pydantic import BeforeValidator

    FileName = Annotated[str, BeforeValidator(file_name)]


RowId = conint(ge=ROW_ID_MIN, le=ROW_ID_MAX)


def fields_set(model: BaseModel) -> set[str]:
    """Noms des champs fournis par l'appelant, en Pydantic v1 comme en v2."""
    return set(model.__fields_set__ if _PYDANTIC_VERSION.startswith("1.") else model.model_fields_set)
