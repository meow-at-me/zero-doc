"""Typed, shared template plan schema; adapters do not own validation contracts."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class Slot(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    target_id: str
    expected_text: str
    source_node_ids: list[str] = Field(min_length=1)
    run_texts: list[str] | None = None
    text_color: Literal["#000000"] | None = None

class TableLayout(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    table_index: int = Field(ge=0)
    op: Literal['inline_table']
    row_min_heights_twips: dict[int, int] = Field(default_factory=dict)
    page_break_before: bool = False

    @field_validator('row_min_heights_twips', mode='before')
    @classmethod
    def json_row_keys(cls, value):
        if not isinstance(value,dict): return value
        return {int(k) if isinstance(k,str) and k.isascii() and k.isdigit() else k:v for k,v in value.items()}


class EmptyParagraphRemoval(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    op: Literal['remove_empty_paragraph']
    target_id: str
    expected_text: str


class GuidanceTableRemoval(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    op: Literal['remove_guidance_table']
    target_id: str
    table_index: int = Field(default=0, ge=0)
    expected_text: str
    reason: str = Field(min_length=1)
    join_following_page: bool = False


class TemplatePlan(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    schema_version: Literal['1']
    source_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    template_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    protected_node_ids: list[str] = Field(default_factory=list)
    table_layout: list[TableLayout] = Field(default_factory=list)
    required_node_ids: list[str] = Field(default_factory=list)
    slots: list[Slot]
    formula_cells: dict[str,str] = Field(default_factory=dict)
    grow_mapped_rows: bool = False
    compact_body_spacing: bool = False
    hwpx_layout: list[EmptyParagraphRemoval | GuidanceTableRemoval] = Field(default_factory=list)

