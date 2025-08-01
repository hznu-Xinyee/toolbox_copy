"""app"""

import os
import uuid
import logging

import requests
from fastapi import FastAPI
from pydantic import BaseModel, Field
from sqlmodel import select, insert

from toolbox.models.database.task import TaskTable
from toolbox.tools.core_wrapper import CoreWrapperRequest, CoreWrapperResult
from toolbox.tools.download_tiktok_video import (
    DownloadTikTokVideoRequest,
    DownloadTikTokVideoResult,
)
from toolbox.tools.extract_video_script import (
    ExtractVideoScriptRequest,
    ExtractVideoScriptResult,
)
from toolbox.tools.search_rednote_note import (
    SearchRednoteNoteRequest,
    SearchRednoteNoteResult,
)
from toolbox.tools.search_tiktok_video import (
    SearchTikTokVideoRequest,
    SearchTikTokVideoResult,
)
from toolbox.tools.divide_material import (
    DivideMaterialRequest,
    DivideMaterialResult,
)
from toolbox.utils.utils import utils

ecs = FastAPI()

CoreWrapperECSSubmitRequest = CoreWrapperRequest
ExtractVideoScriptECSSubmitRequest = ExtractVideoScriptRequest
SearchRednoteNoteECSSubmitRequest = SearchRednoteNoteRequest
SearchTikTokVideoECSSubmitRequest = SearchTikTokVideoRequest
DownloadTikTokVideoECSSubmitRequest = DownloadTikTokVideoRequest
DivideMaterialECSSubmitRequest = DivideMaterialRequest

logger = logging.getLogger(__name__)


class ECSSubmitResponse(BaseModel):
    """Toolbox 提交响应体"""

    task_id: str = Field(description="任务 ID")


class ECSQueryResponse(BaseModel):
    """Toolbox 查询响应体"""

    task_id: str = Field(description="任务 ID")
    tool: str = Field(description="工具名称")
    status: str = Field(description="任务状态")


def ecs_submit(fn_name: str, item: BaseModel):
    task_id = str(uuid.uuid4())
    body = item.model_dump(exclude_none=True)
    body["task_id"] = task_id
    headers = {
        "X-Fc-Invocation-Type": "Async",
        "Authorization": f"Bearer {os.getenv('TOKEN')}",
    }

    with utils.db_utils.get_session() as session:
        insert_stmt = insert(TaskTable).values(
            task_id=uuid.UUID(task_id),
            tool=fn_name,
            status="pending",
            message="任务正在处理",
            request_body=body,
        )
        session.exec(insert_stmt)
        session.commit()

    logger.info(f"提交任务 {task_id} 至 {fn_name}, 请求体: {body}")
    response = requests.post(
        f"{os.getenv('FC_URL')}/{fn_name}/",
        headers=headers,
        json=body,
    )
    logger.info(f"任务 {task_id} 提交成功, 响应: {response}")
    return ECSSubmitResponse(task_id=task_id)


@ecs.post("/submit/core_wrapper", response_model=ECSSubmitResponse)
async def submit_core_wrapper(
    item: CoreWrapperECSSubmitRequest,
) -> ECSSubmitResponse:
    return ecs_submit("core_wrapper", item)


@ecs.post("/submit/download_tiktok_video", response_model=ECSSubmitResponse)
async def submit_download_tiktok_video(
    item: DownloadTikTokVideoECSSubmitRequest,
) -> ECSSubmitResponse:
    return ecs_submit("download_tiktok_video", item)


@ecs.post("/submit/extract_video_script", response_model=ECSSubmitResponse)
async def submit_extract_video_script(
    item: ExtractVideoScriptECSSubmitRequest,
) -> ECSSubmitResponse:
    return ecs_submit("extract_video_script", item)


@ecs.post("/submit/search_rednote_note", response_model=ECSSubmitResponse)
async def submit_search_rednote_note(
    item: SearchRednoteNoteECSSubmitRequest,
) -> ECSSubmitResponse:
    return ecs_submit("search_rednote_note", item)


@ecs.post("/submit/search_tiktok_video", response_model=ECSSubmitResponse)
async def submit_search_tiktok_video(
    item: SearchTikTokVideoECSSubmitRequest,
) -> ECSSubmitResponse:
    return ecs_submit("search_tiktok_video", item)


@ecs.post("/submit/divide_material", response_model=ECSSubmitResponse)
async def submit_divide_material(
    item: DivideMaterialECSSubmitRequest,
) -> ECSSubmitResponse:
    return ecs_submit("divide_material", item)


class CoreWrapperECSQueryResponse(ECSQueryResponse):
    result: CoreWrapperResult | None


class DownloadTikTokVideoECSQueryResponse(ECSQueryResponse):
    result: DownloadTikTokVideoResult | None


class ExtractVideoScriptECSQueryResponse(ECSQueryResponse):
    result: ExtractVideoScriptResult | None


class SearchRednoteNoteECSQueryResponse(ECSQueryResponse):
    result: SearchRednoteNoteResult | None


class SearchTikTokVideoECSQueryResponse(ECSQueryResponse):
    result: SearchTikTokVideoResult | None


class DivideMaterialECSQueryResponse(ECSQueryResponse):
    result: DivideMaterialResult | None


def ecs_query(fn_name: str, task_id: str, result_class):
    with utils.db_utils.get_session() as session:
        select_stmt = (
            select(TaskTable)
            .where(TaskTable.task_id == uuid.UUID(task_id))
            .where(TaskTable.tool == fn_name)
        )
        result = session.exec(select_stmt).first()
    if not result:
        return None
    else:
        return result_class.model_validate(
            {
                "task_id": str(result.task_id),
                "tool": result.tool,
                "status": result.status,
                "result": result.result_body,
            }
        )


@ecs.get("/query/core_wrapper/{task_id}", response_model=CoreWrapperECSQueryResponse)
async def query_core_wrapper(task_id: str) -> CoreWrapperECSQueryResponse:
    return ecs_query(
        fn_name="core_wrapper",
        task_id=task_id,
        result_class=CoreWrapperECSQueryResponse,
    )


@ecs.get(
    "/query/download_tiktok_video/{task_id}",
    response_model=DownloadTikTokVideoECSQueryResponse,
)
async def query_download_tiktok_video(
    task_id: str,
) -> DownloadTikTokVideoECSQueryResponse:
    return ecs_query(
        fn_name="download_tiktok_video",
        task_id=task_id,
        result_class=DownloadTikTokVideoECSQueryResponse,
    )


@ecs.get(
    "/query/extract_video_script/{task_id}",
    response_model=ExtractVideoScriptECSQueryResponse,
)
async def query_extract_video_script(
    task_id: str,
) -> ExtractVideoScriptECSQueryResponse:
    return ecs_query(
        fn_name="extract_video_script",
        task_id=task_id,
        result_class=ExtractVideoScriptECSQueryResponse,
    )


@ecs.get(
    "/query/search_rednote_note/{task_id}",
    response_model=SearchRednoteNoteECSQueryResponse,
)
async def query_search_rednote_note(
    task_id: str,
) -> SearchRednoteNoteECSQueryResponse:
    return ecs_query(
        fn_name="search_rednote_note",
        task_id=task_id,
        result_class=SearchRednoteNoteECSQueryResponse,
    )


@ecs.get(
    "/query/search_tiktok_video/{task_id}",
    response_model=SearchTikTokVideoECSQueryResponse,
)
async def query_search_tiktok_video(
    task_id: str,
) -> SearchTikTokVideoECSQueryResponse:
    return ecs_query(
        fn_name="search_tiktok_video",
        task_id=task_id,
        result_class=SearchTikTokVideoECSQueryResponse,
    )


@ecs.get(
    "/query/divide_material/{task_id}",
    response_model=DivideMaterialECSQueryResponse,
)
async def query_divide_material(
    task_id: str,
) -> DivideMaterialECSQueryResponse:
    return ecs_query(
        fn_name="divide_material",
        task_id=task_id,
        result_class=DivideMaterialECSQueryResponse,
    )
