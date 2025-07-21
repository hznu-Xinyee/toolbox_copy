"""extract_video_script 表"""

import uuid
from datetime import datetime

from sqlalchemy.sql import func
from sqlmodel import (
    INTEGER,
    JSON,
    TIMESTAMP,
    UUID,
    Column,
    Field,
    Identity,
    SQLModel,
)


class ExtractVideoScriptTable(SQLModel, table=True):
    """extract_video_script 表"""

    __tablename__ = "extract_video_script"

    id: int | None = Field(
        description="ID",
        sa_column=Column(
            INTEGER,
            Identity(always=True),
            nullable=False,
            primary_key=True,
        ),
    )
    task_id: uuid.UUID = Field(
        description="任务 ID",
        sa_column=Column(
            UUID,
            nullable=False,
        ),
    )
    data: dict | None = Field(
        description="数据",
        sa_column=Column(
            JSON,
            nullable=True,
        ),
    )

    created_at: datetime | None = Field(
        description="创建时间",
        sa_column=Column(
            TIMESTAMP(timezone=True),
            server_default=func.now(),
            nullable=False,
        ),
    )
    updated_at: datetime | None = Field(
        description="更新时间",
        sa_column=Column(
            TIMESTAMP(timezone=True),
            nullable=False,
            server_default=func.now(),
            onupdate=func.now(),
        ),
    )
