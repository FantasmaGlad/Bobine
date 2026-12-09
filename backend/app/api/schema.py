from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, conint

from app.api.contract import ROW_ID_MAX, ROW_ID_MIN
from app.paths.names import file_name


class OrmModel(BaseModel):
    """Model read from a SQLAlchemy object."""

    model_config = ConfigDict(from_attributes=True)


class OpenModel(BaseModel):
    model_config = ConfigDict(extra="allow")


FileName = Annotated[str, BeforeValidator(file_name)]
RowId = conint(ge=ROW_ID_MIN, le=ROW_ID_MAX)
