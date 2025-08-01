"""task 表"""

import uuid
from datetime import datetime

from sqlalchemy.sql import func
from sqlmodel import (
    INTEGER,
    JSON,
    TIMESTAMP,
    UUID,
    VARCHAR,
    Column,
    Field,
    Identity,
    SQLModel,
)


class TaskTable(SQLModel, table=True):
    """task 表"""

    __tablename__ = "task"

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
        default_factory=uuid.uuid4,
        sa_column=Column(
            UUID(as_uuid=True),
            nullable=False,
        ),
    )
    tool: str | None = Field(
        description="工具名称",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
    status: str | None = Field(
        description="任务状态",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
    message: str | None = Field(
        description="状态信息",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
    request_body: dict | None = Field(
        description="请求体",
        sa_column=Column(
            JSON,
            nullable=True,
        ),
    )
    result_body: dict | None = Field(
        description="结果",
        sa_column=Column(
            JSON,
            nullable=True,
        ),
    )

    created_at: datetime | None = Field(
        description="创建时间",
        sa_column=Column(
            TIMESTAMP(timezone=True),
            nullable=False,
            server_default=func.now(),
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
