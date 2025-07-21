"""get_video_link 表"""

import uuid

from sqlmodel import (
    INTEGER,
    JSON,
    UUID,
    VARCHAR,
    Column,
    Field,
    Identity,
    SQLModel,
)


class GetVideoLinkTable(SQLModel, table=True):
    """get_video_link 表"""

    __tablename__ = "get_video_link"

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
    result: list | None = Field(
        description="结果",
        sa_column=Column(
            JSON,
            nullable=True,
        ),
    )
    xlsx_download_link: str | None = Field(
        description="XLSX 下载链接",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
    csv_download_link: str | None = Field(
        description="CSV 下载链接",
        sa_column=Column(
            VARCHAR,
            nullable=True,
        ),
    )
