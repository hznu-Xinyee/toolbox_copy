"""小红书爬虫"""

import json
import logging
from typing import Literal

from PIL import Image
from pillow_heif import register_heif_opener
from pydantic import BaseModel, Field
from sqlalchemy import insert, select, update

from toolbox.models.database.rednote_note import RednoteNoteTable
from toolbox.tools.common import (
    ToolboxFCRequest,
    update_task,
)
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)

register_heif_opener()


class SearchRednoteNoteRequest(BaseModel):
    """小红书爬虫请求体"""

    keyword: str = Field(description="关键词")
    count: int = Field(description="搜索数量")
    sort_type: Literal[
        "general",
        "time_descending",
        "popularity_descending",
        "comment_descending",
        "collect_descending",
    ] = Field(
        default="general",
        description="""
排序规则.
- "general": 综合排序（默认）
- "time_descending": 最新发布
- "popularity_descending": 最多点赞
- "comment_descending": 最多评论
- "collect_descending": 最多收藏
""",
    )
    filter_note_type: Literal[
        "不限",
        "视频笔记",
        "普通笔记",
    ] = Field(
        default="不限",
        description="""
筛选笔记类型.
- "不限": 所有类型（默认）
- "视频笔记": 仅视频
- "普通笔记": 仅图文
""",
    )
    filter_note_time: Literal[
        "不限",
        "一天内",
        "一周内",
        "半年内",
    ] = Field(
        default="不限",
        description="""
筛选笔记发布时间.
- "不限": 所有时间（默认）
- "一天内": 24小时内
- "一周内": 7天内
- "半年内": 6个月内
""",
    )
    search_limit: int = Field(default=20, description="最多请求次数")


class SearchRednoteNoteFCRequest(ToolboxFCRequest, SearchRednoteNoteRequest):
    pass


class SearchRednoteNoteResult(BaseModel):
    """小红书笔记搜索结果体"""

    notes: list[RednoteNoteTable] = Field(description="笔记列表")


def search_rednote_note(args: SearchRednoteNoteFCRequest):
    """小红书爬虫

    Args:
        args (SearchRednoteNoteFCRequest): 请求体.
    """
    task_id = args.task_id

    update_task(
        task_id=task_id,
        tool="search_rednote_note",
        status="processing",
        message="任务正在处理",
        request_body=args,
        result_body=None,
    )

    try:
        keyword = args.keyword
        count = args.count
        sort_type = args.sort_type
        filter_note_type = args.filter_note_type
        filter_note_time = args.filter_note_time
        search_limit = args.search_limit

        logger.info(
            "开始搜索小红书笔记, keyword: %s, count: %d, sort_type: %s, filter_note_type: %s, filter_note_time: %s",
            keyword,
            count,
            sort_type,
            filter_note_type,
            filter_note_time,
        )

        note_search_results = utils.tikhub_utils.rednote_search_notes(
            keyword=keyword,
            count=count,
            sort_type=sort_type,
            filter_note_type=filter_note_type,
            filter_note_time=filter_note_time,
            search_limit=search_limit,
        )
        results = []
        for note in note_search_results:
            with utils.db_utils.get_session() as session:
                select_stmt = select(RednoteNoteTable).where(
                    RednoteNoteTable.note_id == note.note_id
                )
                existing_note = session.exec(select_stmt).first()
                if existing_note:
                    existing_note = existing_note[0]

            # 上传原始 JSON 到 OSS
            original_json_data_oss_path = (
                f"toolbox/rednote_note/json/{note.note_id}.json"
            )
            original_json_data_local_path = f"{note.note_id}.json"
            with open(original_json_data_local_path, "w", encoding="utf-8") as f:
                f.write(
                    json.dumps(note.original_json_data, ensure_ascii=False, indent=4)
                )
            utils.aliyun_oss_utils.upload(
                local_path=original_json_data_local_path,
                key=original_json_data_oss_path,
                acl="public-read",
            )

            # 上传视频到 OSS
            video_oss_path = None
            if existing_note:
                logger.info("数据库中已存在 %s 的数据, 跳过视频上传", note.note_id)
                video_oss_path = existing_note.video_oss_path
            else:
                if note.video_urls:
                    success = False
                    for video_url in note.video_urls:
                        video_local_path = utils.download_utils.download(
                            url=video_url,
                            file_basename=str(note.note_id),
                        )
                        if video_local_path is None:
                            continue
                        video_oss_path = (
                            f"toolbox/rednote_note/video/{video_local_path}"
                        )
                        utils.aliyun_oss_utils.upload(
                            local_path=video_local_path,
                            key=video_oss_path,
                            acl="public-read",
                        )
                        success = True
                        break
                    if not success:
                        logger.warning(
                            "未能下载 %s 的视频, 跳过该视频的上传", note.note_id
                        )
                        video_oss_path = None
                        continue

            image_oss_paths = []
            if existing_note:
                logger.info("数据库中已存在 %s 的数据, 跳过图片上传", note.note_id)
                image_oss_paths = existing_note.image_oss_paths
            else:
                if note.image_urls:
                    for image_idx, image_urls in enumerate(note.image_urls):
                        success = False
                        for image_url in image_urls:
                            image_local_path = utils.download_utils.download(
                                url=image_url,
                                file_basename=f"{note.note_id}_{image_idx}",
                            )
                            if image_local_path is None:
                                continue
                            if image_local_path.lower().endswith((".heif", ".heic")):
                                logger.info(
                                    "转换 HEIF/HEIC 图片 %s 为 PNG 格式",
                                    image_local_path,
                                )
                                image = Image.open(image_local_path)
                                image_local_path = f"{image_local_path}.png"
                                image.save(image_local_path, "PNG")
                            image_oss_path = (
                                f"toolbox/rednote_note/images/{image_local_path}"
                            )
                            utils.aliyun_oss_utils.upload(
                                local_path=image_local_path,
                                key=image_oss_path,
                                acl="public-read",
                            )
                            image_oss_paths.append(image_oss_path)
                            success = True
                            break
                        if not success:
                            logger.warning(
                                "未能下载 %s 的第 %s 张图片",
                                note.note_id,
                                image_idx + 1,
                            )
                if not image_oss_paths:
                    logger.warning("未能下载 %s 的任何图片", note.note_id)
                    image_oss_paths = None

            results.append(
                RednoteNoteTable(
                    note_id=note.note_id,
                    original_json_data_oss_path=original_json_data_oss_path,
                    title=note.title,
                    description=note.description,
                    like_count=note.like_count,
                    comment_count=note.comment_count,
                    share_count=note.share_count,
                    nice_count=note.nice_count,
                    image_oss_paths=image_oss_paths,
                    video_oss_path=video_oss_path,
                )
            )

            # 插入到数据库
            if not existing_note:
                stmt = insert(RednoteNoteTable).values(
                    note_id=note.note_id,
                    original_json_data_oss_path=original_json_data_oss_path,
                    title=note.title,
                    description=note.description,
                    like_count=note.like_count,
                    comment_count=note.comment_count,
                    share_count=note.share_count,
                    nice_count=note.nice_count,
                    image_oss_paths=image_oss_paths,
                    video_oss_path=video_oss_path,
                )
            else:
                stmt = (
                    update(RednoteNoteTable)
                    .where(RednoteNoteTable.note_id == note.note_id)
                    .values(
                        note_id=note.note_id,
                        original_json_data_oss_path=original_json_data_oss_path,
                        title=note.title,
                        description=note.description,
                        like_count=note.like_count,
                        comment_count=note.comment_count,
                        share_count=note.share_count,
                        nice_count=note.nice_count,
                        image_oss_paths=image_oss_paths,
                        video_oss_path=video_oss_path,
                    )
                )
            with utils.db_utils.get_session() as session:
                session.execute(stmt)
                session.commit()
        logger.info("任务 %s 运行成功", task_id)
        update_task(
            task_id=task_id,
            tool="search_rednote_note",
            status="success",
            message="运行成功",
            request_body=args,
            result_body=SearchRednoteNoteResult(notes=results),
        )
    except Exception as e:
        logger.exception(f"任务 {task_id} 运行失败: {e}")
        update_task(
            task_id=task_id,
            tool="search_rednote_note",
            status="failed",
            message=f"运行失败: {e}",
            request_body=args,
            result_body=None,
        )
