"""search_tiktok_video 表"""

import uuid
from datetime import datetime

from sqlalchemy.sql import func
from sqlmodel import (
    INTEGER,
    TEXT,
    TIMESTAMP,
    UUID,
    VARCHAR,
    Column,
    Field,
    Identity,
    SQLModel,
)


class DownloadTikTokVideoTable(SQLModel, table=True):
    """download_tiktok_video 表"""

    __tablename__ = "download_tiktok_video"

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
    aweme_id: str | None = Field(
        description="tiktok aweme ID",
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
    description: str | None = Field(
        description="笔记描述",
        sa_column=Column(
            TEXT,
            nullable=True,
        ),
    )
    bookmark_count: int | None = Field(
        description="收藏数",
        sa_column=Column(
            INTEGER,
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
    play_count: int | None = Field(
        description="播放数",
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
    download_count: int | None = Field(
        description="下载数",
        sa_column=Column(
            INTEGER,
            nullable=True,
        ),
    )
    share_url: str | None = Field(
        description="视频分享链接",
        sa_column=Column(
            TEXT,
            nullable=True,
        ),
    )
    cover_oss_path: str | None = Field(
        description="封面 OSS 路径",
        sa_column=Column(
            TEXT,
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
    music_title: str | None = Field(
        description="音乐标题",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
    music_author: str | None = Field(
        description="音乐作者",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
    music_oss_path: str | None = Field(
        description="音乐 OSS 路径",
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
