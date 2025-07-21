"""search_rednote_note 表"""

import uuid
from datetime import datetime

from sqlalchemy.sql import func
from sqlmodel import (
    INTEGER,
    JSON,
    TEXT,
    TIMESTAMP,
    UUID,
    VARCHAR,
    Column,
    Field,
    Identity,
    SQLModel,
)


class SearchRednoteNoteTable(SQLModel, table=True):
    """search_rednote_note 表"""

    __tablename__ = "search_rednote_note"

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
    note_id: str | None = Field(
        description="笔记 ID",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
    original_json_data_oss_path: str | None = Field(
        description="原始 JSON 数据 OSS 路径",
        sa_column=Column(
            TEXT,
            nullable=True,
        ),
    )
    title: str | None = Field(
        description="笔记标题",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
    description: str | None = Field(
        description="笔记描述",
        sa_column=Column(
            TEXT,
            nullable=True,
        ),
    )
    like_count: int | None = Field(
        description="点赞数",
        sa_column=Column(
            INTEGER,
            nullable=True,
        ),
    )
    comment_count: int | None = Field(
        description="评论数",
        sa_column=Column(
            INTEGER,
            nullable=True,
        ),
    )
    share_count: int | None = Field(
        description="分享数",
        sa_column=Column(
            INTEGER,
            nullable=True,
        ),
    )
    nice_count: int | None = Field(
        description="赞同数",
        sa_column=Column(
            INTEGER,
            nullable=True,
        ),
    )
    image_oss_paths: list | None = Field(
        description="图片 OSS 路径列表",
        sa_column=Column(
            JSON,
            nullable=True,
        ),
    )
    video_oss_path: str | None = Field(
        description="视频 OSS 路径",
        sa_column=Column(
            TEXT,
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
