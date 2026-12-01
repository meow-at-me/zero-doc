from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    op: Literal["replace_text"]
    target_id: str
    expected_text: str
    text: str
    reason: str

    @field_validator('text', 'expected_text')
    @classmethod
    def xml_text(cls, value):
        if any(not (ord(c) in (9,10,13) or 0x20 <= ord(c) <= 0xD7FF or
                    0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF) for c in value):
            raise ValueError('Text contains a character prohibited by XML 1.0.')
        return value

class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal["1"]
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    mode: Literal["format_only", "readability", "restructure"] = "readability"
    protected_node_ids: list[str] = Field(default_factory=list)
    operations: list[Operation]
