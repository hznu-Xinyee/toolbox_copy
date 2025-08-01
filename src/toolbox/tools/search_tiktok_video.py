"""TikTok 视频爬虫"""

import json
import logging
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import insert, select, update

from toolbox.models.database.tiktok_video import TikTokVideoTable
from toolbox.tools.common import (
    ToolboxFCRequest,
    update_task,
)
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)


class SearchTikTokVideoRequest(BaseModel):
    """TikTok 视频爬虫请求体"""

    keyword: str = Field(description="关键词")
    count: int = Field(description="搜索数量")
    sort_type: Literal[0, 1] = Field(
        default=1,
        description="""
排序.
- 0: 相关度
- 1: 最多点赞
""",
    )
    publish_time: Literal[0, 1, 7, 30, 90, 180] = Field(
        default=0,
        description="""
发布时间.
- 0: 不限制
- 1: 最近一天
- 7: 最近一周
- 30: 最近一个月
- 90: 最近三个月
- 180: 最近半年
""",
    )
    search_limit: int = Field(default=20, description="最多请求次数, 防止死循环")
    each_count: int = Field(default=20, description="每次请求搜索次数")


class SearchTikTokVideoFCRequest(ToolboxFCRequest, SearchTikTokVideoRequest):
    pass


class SearchTikTokVideoResult(BaseModel):
    """TikTok 视频爬虫结果体"""

    aweme_infos: list[TikTokVideoTable] = Field(description="作品列表")


def search_tiktok_video(args: SearchTikTokVideoFCRequest) -> None:
    """TikTok 视频爬虫

    Args:
        args (SearchTikTokVideoFCRequest): 请求体.
    """
    task_id = args.task_id

    update_task(
        task_id=task_id,
        tool="search_tiktok_video",
        status="processing",
        message="任务正在处理",
        request_body=args,
        result_body=None,
    )

    try:
        video_search_result = utils.tikhub_utils.tiktok_fetch_video_search_result(
            keyword=args.keyword,
            count=args.count,
            sort_type=args.sort_type,
            publish_time=args.publish_time,
            search_limit=args.search_limit,
            each_count=args.each_count,
        )
        results = []
        for result in video_search_result:
            with utils.db_utils.get_session() as session:
                select_stmt = select(TikTokVideoTable).where(
                    TikTokVideoTable.aweme_id == result.aweme_id
                )
                existing_video = session.execute(select_stmt).first()
                if existing_video:
                    existing_video = existing_video[0]

            # 上传原始 JSON 到 OSS
            original_json_data_oss_path = (
                f"toolbox/tiktok_video/json/{result.aweme_id}.json"
            )
            original_json_data_local_path = f"{result.aweme_id}.json"
            with open(original_json_data_local_path, "w", encoding="utf-8") as f:
                f.write(
                    json.dumps(result.original_json_data, ensure_ascii=False, indent=4)
                )
            utils.aliyun_oss_utils.upload(
                local_path=original_json_data_local_path,
                key=original_json_data_oss_path,
                acl="public-read",
            )

            # 上传视频到 OSS
            video_oss_path = None
            if existing_video:
                logger.info("数据库中已存在 %s 的数据, 跳过视频上传", result.aweme_id)
                video_oss_path = existing_video.video_oss_path
            else:
                if result.video_urls:
                    widths = list(result.video_urls.keys())
                    download_width = max([width for width in widths if width <= 1080])
                    video_urls = result.video_urls[download_width]
                    success = False
                    for video_url in video_urls:
                        video_local_path = utils.download_utils.download(
                            url=video_url,
                            file_basename=str(result.aweme_id),
                        )
                        if video_local_path is None:
                            continue
                        video_oss_path = (
                            f"toolbox/tiktok_video/video/{video_local_path}"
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
                            "未能下载 %s 的视频, 跳过该视频的上传", result.aweme_id
                        )
                        video_oss_path = None
                        continue

            # 上传封面到 OSS
            cover_oss_path = None
            if existing_video:
                logger.info("数据库中已存在 %s 的数据, 跳过封面上传", result.aweme_id)
                cover_oss_path = existing_video.cover_oss_path
            else:
                if result.cover_urls:
                    success = False
                    for cover_url in result.cover_urls:
                        cover_local_path = utils.download_utils.download(
                            url=cover_url,
                            file_basename=str(result.aweme_id),
                        )
                        if cover_local_path is None:
                            continue
                        cover_oss_path = (
                            f"toolbox/tiktok_video/cover/{cover_local_path}"
                        )
                        utils.aliyun_oss_utils.upload(
                            local_path=cover_local_path,
                            key=cover_oss_path,
                            acl="public-read",
                        )
                        success = True
                        break
                    if not success:
                        logger.warning(
                            "未能下载 %s 的封面, 跳过该封面的上传", result.aweme_id
                        )
                        cover_oss_path = None

            # 上传音乐到 OSS
            music_oss_path = None
            if existing_video:
                logger.info("数据库中已存在 %s 的数据, 跳过音乐上传", result.aweme_id)
                music_oss_path = existing_video.music_oss_path
            else:
                if result.music_urls:
                    success = False
                    for music_url in result.music_urls:
                        music_local_path = utils.download_utils.download(
                            url=music_url,
                            file_basename=str(result.aweme_id),
                        )
                        if music_local_path is None:
                            continue
                        music_oss_path = (
                            f"toolbox/tiktok_video/music/{music_local_path}"
                        )
                        utils.aliyun_oss_utils.upload(
                            local_path=music_local_path,
                            key=music_oss_path,
                            acl="public-read",
                        )
                        success = True
                        break
                    if not success:
                        logger.warning(
                            "未能下载 %s 的音乐, 跳过该音乐的上传", result.aweme_id
                        )
                        music_oss_path = None

            results.append(
                TikTokVideoTable(
                    aweme_id=result.aweme_id,
                    original_json_data_oss_path=original_json_data_oss_path,
                    description=result.description,
                    bookmark_count=result.bookmark_count,
                    like_count=result.like_count,
                    comment_count=result.comment_count,
                    play_count=result.play_count,
                    share_count=result.share_count,
                    download_count=result.download_count,
                    share_url=result.share_url,
                    cover_oss_path=cover_oss_path,
                    video_oss_path=video_oss_path,
                    music_title=result.music_title,
                    music_author=result.music_author,
                    music_oss_path=music_oss_path,
                )
            )

            # 插入到数据库
            if not existing_video:
                stmt = insert(TikTokVideoTable).values(
                    aweme_id=result.aweme_id,
                    original_json_data_oss_path=original_json_data_oss_path,
                    description=result.description,
                    bookmark_count=result.bookmark_count,
                    like_count=result.like_count,
                    comment_count=result.comment_count,
                    play_count=result.play_count,
                    share_count=result.share_count,
                    download_count=result.download_count,
                    share_url=result.share_url,
                    cover_oss_path=cover_oss_path,
                    video_oss_path=video_oss_path,
                    music_title=result.music_title,
                    music_author=result.music_author,
                    music_oss_path=music_oss_path,
                )
            else:
                stmt = (
                    update(TikTokVideoTable)
                    .where(TikTokVideoTable.aweme_id == result.aweme_id)
                    .values(
                        original_json_data_oss_path=original_json_data_oss_path,
                        description=result.description,
                        bookmark_count=result.bookmark_count,
                        like_count=result.like_count,
                        comment_count=result.comment_count,
                        play_count=result.play_count,
                        share_count=result.share_count,
                        download_count=result.download_count,
                        share_url=result.share_url,
                        cover_oss_path=cover_oss_path,
                        video_oss_path=video_oss_path,
                        music_title=result.music_title,
                        music_author=result.music_author,
                        music_oss_path=music_oss_path,
                    )
                )
            with utils.db_utils.get_session() as session:
                session.execute(stmt)
                session.commit()

        logger.info("任务 %s 运行成功", task_id)
        update_task(
            task_id=task_id,
            tool="search_tiktok_video",
            status="success",
            message="运行成功",
            request_body=args,
            result_body=SearchTikTokVideoResult(aweme_infos=results),
        )
    except Exception as e:
        logger.exception("任务 %s 运行失败: %s", task_id, e)
        update_task(
            task_id=task_id,
            tool="search_tiktok_video",
            status="failed",
            message=f"运行失败: {e}",
            request_body=args,
            result_body=None,
        )
