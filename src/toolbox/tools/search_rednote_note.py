"""小红书爬虫"""

import json
import logging
from typing import Literal

from PIL import Image
from pillow_heif import register_heif_opener
from pydantic import BaseModel, Field
from sqlalchemy import insert

from toolbox.models.database.search_rednote_note import SearchRednoteNoteTable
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


class RednoteNote(BaseModel):
    """小红书笔记信息.

    Attributes:
        original_json_data (dict): 原始 JSON 数据.
        note_id (str | None): 笔记 ID.
        type (str | None): 笔记类型.
            - normal: 图文
            - video: 视频
        title (str | None): 标题.
        description (str | None): 描述.
        like_count (int | None): 点赞数.
        comment_count (int | None): 评论数.
        share_count (int | None): 分享数.
        nice_count (int | None): 赞同数.
        image_urls (list[list[str]] | None): 图片链接列表, 每个子列表为不同尺寸的图片链接.
        video_urls (list[str] | None): 视频链接列表.
    """

    original_json_data: dict

    note_id: str | None = None
    type: str | None = None

    title: str | None = None
    description: str | None = None
    like_count: int | None = None
    comment_count: int | None = None
    share_count: int | None = None
    nice_count: int | None = None

    image_urls: list[list[str]] | None = None
    video_urls: list[str] | None = None


class SearchRednoteNoteResult(BaseModel):
    """小红书笔记搜索结果体"""

    notes: list[SearchRednoteNoteTable] = Field(description="笔记列表")


def _rednote_parse_note(data: dict) -> RednoteNote:
    """解析小红书笔记数据

    Args:
        data (dict): 小红书笔记数据.

    Returns:
        RednoteNote: 小红书笔记对象.

    Raises:
        RuntimeError: 如果 note_id 为 None.
    """
    logger.debug("开始解析笔记数据 %s", json.dumps(data, ensure_ascii=False))

    note_id = data.get("id")
    if note_id is None:
        raise RuntimeError("无效的笔记数据, note_id 为 None")

    type = data.get("type")
    title = data.get("title")
    description = data.get("desc")
    like_count = data.get("liked_count")
    comment_count = data.get("comments_count")
    share_count = data.get("shared_count")
    nice_count = data.get("nice_count")

    image_urls = []
    images_list = data.get("images_list", [])
    for it in images_list:
        urls = []
        if it.get("url_size_large"):
            urls.append(it["url_size_large"])
        if it.get("url"):
            urls.extend(it["url"])
        image_urls.append(urls)
    if not image_urls:
        image_urls = None

    video_urls = None
    if "video_info_v2" in data:
        video_urls = []
        video_stream = data["video_info_v2"]["media"]["stream"]
        for codec in ["h264", "h265", "h266", "av1"]:
            try:
                for it in video_stream[codec]:
                    video_urls.append(it["master_url"])
                    video_urls.extend(it["backup_urls"])
            except Exception:
                logger.debug(f"未找到 {codec} 编码的视频流")

    return RednoteNote(
        original_json_data=data,
        note_id=note_id,
        type=type,
        title=title,
        description=description,
        like_count=like_count,
        comment_count=comment_count,
        share_count=share_count,
        nice_count=nice_count,
        image_urls=image_urls,
        video_urls=video_urls,
    )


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

        url = "https://api.tikhub.io/api/v1/xiaohongshu/app/search_notes"
        params = {
            "keyword": keyword,
            "page": 1,
            "sort_type": sort_type,
            "filter_note_type": filter_note_type,
            "filter_note_time": filter_note_time,
        }

        search_count = 0
        note_search_results: list[RednoteNote] = []
        note_search_result_ids = []

        while search_count < search_limit and len(note_search_results) < count:
            logger.info(
                "请求 TikHub API, url: %s, params: %s",
                url,
                params,
            )
            response = utils.tikhub_utils.session.get(url, params=params)
            if response.status_code != 200:
                logger.error("请求 TikHub API 失败, 状态码: %d", response.status_code)
                break
            response = response.json()
            repeat = True
            for data in response["data"]["data"]["items"]:
                try:
                    if data.get("model_type") != "note":
                        logger.debug("跳过非笔记数据: %s", data)
                        continue
                    note = _rednote_parse_note(data["note"])
                    if note.note_id in note_search_result_ids:
                        logger.info(
                            "已存在的笔记 ID: %s, 跳过",
                            note.note_id,
                        )
                        continue
                    note_search_result_ids.append(note.note_id)
                    note_search_results.append(note)
                    repeat = False
                except Exception as e:
                    logger.exception("解析小红书笔记数据失败 %s", e)

            if repeat:
                logger.info("返回的数据全部重复, 可能已搜索完所有可用视频, 退出")
                break

            search_count += 1
            params["page"] += 1
            params["search_id"] = response["data"]["searchId"]
            params["session_id"] = response["data"]["sessionId"]

        logger.info("搜索完成, 共找到 %d 个笔记", len(note_search_results))

        results = []
        for note in note_search_results:
            # 上传原始 JSON 到 OSS
            original_json_data_oss_path = (
                f"toolbox/search_rednote_note/{task_id}/json/{note.note_id}.json"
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
            if note.video_urls:
                success = False
                for video_url in note.video_urls:
                    video_local_path = utils.download_utils.download(
                        url=video_url,
                        file_basename=str(note.note_id),
                    )
                    if video_local_path is None:
                        continue
                    video_oss_path = f"toolbox/search_rednote_note/{task_id}/video/{video_local_path}"
                    utils.aliyun_oss_utils.upload(
                        local_path=video_local_path,
                        key=video_oss_path,
                        acl="public-read",
                    )
                    success = True
                    break
                if not success:
                    logger.warning("未能下载 %s 的视频, 跳过该视频的上传", note.note_id)
                    video_oss_path = None
                    continue

            image_oss_paths = []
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
                        image_oss_path = f"toolbox/search_rednote_note/{task_id}/images/{image_local_path}"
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
                            "未能下载 %s 的第 %s 张图片", note.note_id, image_idx + 1
                        )
            if not image_oss_paths:
                logger.warning("未能下载 %s 的任何图片", note.note_id)
                image_oss_paths = None
            else:
                image_oss_paths = json.dumps(image_oss_paths, ensure_ascii=False)

            results.append(
                SearchRednoteNoteTable(
                    task_id=task_id,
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
            insert_stmt = insert(SearchRednoteNoteTable).values(
                task_id=task_id,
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
            with utils.db_utils.get_session() as session:
                session.execute(insert_stmt)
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
