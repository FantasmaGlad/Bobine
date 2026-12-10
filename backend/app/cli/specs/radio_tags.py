from __future__ import annotations

from .model import Spec
from .route import route

SPECS: tuple[Spec, ...] = (
    route("radio-tags", "list", "GET", "/api/radio/tags", "list the tags"),
    route("radio-tags", "add", "POST", "/api/radio/tags", "create a tag", body=("name",), pos=("name",)),
    route("radio-tags", "rename", "PUT", "/api/radio/tags/{tag_id}", "rename a tag", body=("name",), pos=("name",),
          helps={"name": "new name of the tag"}),
    route("radio-tags", "rm", "DELETE", "/api/radio/tags/{tag_id}", "delete a tag", confirm="Delete the tag {tag_id}?"),
)
