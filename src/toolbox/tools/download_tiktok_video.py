"""TikTok 单个视频爬虫"""

import json
import logging

from pydantic import BaseModel, Field
from sqlalchemy import insert, select

from toolbox.models.database.tiktok_video import TikTokVideoTable
from toolbox.tools.common import (
    ToolboxFCRequest,
    update_task,
)
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)


class DownloadTikTokVideoRequest(BaseModel):
    """TikTok 视频下载请求体"""

    aweme_id: str | None = Field(
        default=None, description="作品 ID, 如果提供则下载指定作品"
    )
    share_url: str | None = Field(
        default=None, description="分享链接, 如果提供则从分享链接中获取作品 ID"
    )


class DownloadTikTokVideoFCRequest(ToolboxFCRequest, DownloadTikTokVideoRequest):
    pass


class DownloadTikTokVideoResult(BaseModel):
    """TikTok 视频下载结果"""

    aweme_info: TikTokVideoTable = Field(
        description="TikTok 作品信息",
    )


def download_tiktok_video(args: DownloadTikTokVideoFCRequest) -> None:
    """TikTok 视频爬虫

    Args:
        args (DownloadTikTokVideoFCRequest): 请求体.
    """
    task_id = args.task_id

    update_task(
        task_id=task_id,
        tool="download_tiktok_video",
        status="processing",
        message="任务正在处理",
        request_body=args,
        result_body=None,
    )

    try:
        if args.aweme_id is None and args.share_url is None:
            update_task(
                task_id=task_id,
                tool="download_tiktok_video",
                status="failed",
                message="aweme_id 和 share_url 不能同时为空",
                request_body=args,
                result_body=None,
            )

        aweme_id = args.aweme_id
        if aweme_id is None:
            aweme_id = args.share_url.split("/")[-1].split("?")[0]

        logger.info("检查数据库是否已有数据")
        with utils.db_utils.get_session() as session:
            select_stmt = select(TikTokVideoTable).where(
                TikTokVideoTable.aweme_id == aweme_id
            )
            result = session.exec(select_stmt).first()
        if result:
            logger.info("数据库中已存在 %s 的数据, 跳过", aweme_id)
            update_task(
                task_id=task_id,
                tool="download_tiktok_video",
                status="success",
                message="运行成功",
                request_body=args,
                result_body=DownloadTikTokVideoResult(
                    aweme_info=TikTokVideoTable(
                        **result.model_dump(exclude=["id", "created_at", "updated_at"])
                    )
                ),
            )
            return

        logger.info("数据库中未找到相关记录, 开始下载 TikTok 作品 %s", aweme_id)
        result = utils.tikhub_utils.tiktok_fetch_one_video(aweme_id)

        original_json_data_oss_path = (
            f"toolbox/tiktok_video/json/{result.aweme_id}.json"
        )
        original_json_data_local_path = f"{result.aweme_id}.json"
        with open(original_json_data_local_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(result.original_json_data, ensure_ascii=False, indent=4))
        utils.aliyun_oss_utils.upload(
            local_path=original_json_data_local_path,
            key=original_json_data_oss_path,
            acl="public-read",
        )

        # 上传视频到 OSS
        video_oss_path = None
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
                video_oss_path = f"toolbox/tiktok_video/video/{video_local_path}"
                utils.aliyun_oss_utils.upload(
                    local_path=video_local_path,
                    key=video_oss_path,
                    acl="public-read",
                )
                success = True
                break
            if not success:
                logger.warning("未能下载 %s 的视频, 跳过该视频的上传", result.aweme_id)
                video_oss_path = None

        # 上传封面到 OSS
        cover_oss_path = None
        if result.cover_urls:
            success = False
            for cover_url in result.cover_urls:
                cover_local_path = utils.download_utils.download(
                    url=cover_url,
                    file_basename=str(result.aweme_id),
                )
                if cover_local_path is None:
                    continue
                cover_oss_path = f"toolbox/tiktok_video/cover/{cover_local_path}"
                utils.aliyun_oss_utils.upload(
                    local_path=cover_local_path,
                    key=cover_oss_path,
                    acl="public-read",
                )
                success = True
                break
            if not success:
                logger.warning("未能下载 %s 的封面, 跳过该封面的上传", result.aweme_id)
                cover_oss_path = None

        # 上传音乐到 OSS
        music_oss_path = None
        if result.music_urls:
            success = False
            for music_url in result.music_urls:
                music_local_path = utils.download_utils.download(
                    url=music_url,
                    file_basename=str(result.aweme_id),
                )
                if music_local_path is None:
                    continue
                music_oss_path = f"toolbox/tiktok_video/music/{music_local_path}"
                utils.aliyun_oss_utils.upload(
                    local_path=music_local_path,
                    key=music_oss_path,
                    acl="public-read",
                )
                success = True
                break
            if not success:
                logger.warning("未能下载 %s 的音乐, 跳过该音乐的上传", result.aweme_id)
                music_oss_path = None

        # 插入到数据库
        result_body = TikTokVideoTable(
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

        insert_stmt = insert(TikTokVideoTable).values(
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
        with utils.db_utils.get_session() as session:
            session.execute(insert_stmt)
            session.commit()

        logger.info("任务 %s 运行成功", task_id)
        update_task(
            task_id=task_id,
            tool="download_tiktok_video",
            status="success",
            message="运行成功",
            request_body=args,
            result_body=DownloadTikTokVideoResult(aweme_info=result_body),
        )
    except Exception as e:
        logger.exception("任务 %s 运行失败: %s", task_id, e)
        update_task(
            task_id=task_id,
            tool="download_tiktok_video",
            status="failed",
            message=f"运行失败: {e}",
            request_body=args,
            result_body=None,
        )
