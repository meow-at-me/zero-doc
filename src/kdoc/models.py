from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    op: Literal["replace_text"]
    target_id: str
    expected_text: str
    text: str
    reason: str

class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal["1"]
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    mode: Literal["format_only", "readability", "restructure"] = "readability"
    protected_node_ids: list[str] = Field(default_factory=list)
    operations: list[Operation]
