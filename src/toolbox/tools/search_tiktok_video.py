"""TikTok 视频爬虫"""

import json
import logging
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import insert

from toolbox.models.database.search_tiktok_video import SearchTikTokVideoTable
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

    aweme_infos: list[SearchTikTokVideoTable] = Field(description="作品列表")


class TikTokAweme(BaseModel):
    """TikTok 作品信息.

    Attributes:
        original_json_data (dict): 原始 JSON 数据
        aweme_id (str | None): 作品 ID.
        description (str | None): 作品描述.
        bookmark_count (int | None): 收藏数.
        like_count (int | None): 点赞数.
        comment_count (int | None): 评论数.
        play_count (int | None): 播放数.
        share_count (int | None): 分享数.
        download_count (int | None): 下载数.
        share_url (str | None): 分享链接.
        cover_urls (list[str] | None): 封面链接.
        video_urls (dict[int, list[str]] | None): 视频下载链接.
            key 为视频宽度, value 为链接列表.
        music_title (str | None): 音乐标题.
        music_author (str | None): 音乐作者.
        music_urls (list[str] | None): 音乐下载链接.
    """

    original_json_data: dict

    aweme_id: str | None = None

    description: str | None = None
    bookmark_count: int | None = None
    like_count: int | None = None
    comment_count: int | None = None
    play_count: int | None = None
    share_count: int | None = None
    download_count: int | None = None

    share_url: str | None = None
    cover_urls: list[str] | None = None

    video_urls: dict[int, list[str]] | None = None

    music_title: str | None = None
    music_author: str | None = None
    music_urls: list[str] | None = None


def _tiktok_parse_aweme(data: dict) -> TikTokAweme:
    """解析 TikTok 作品数据

    Args:
        data (dict): TikTok 作品数据.

    Returns:
        TikTokAweme: TikTok 作品对象.

    Raises:
        RuntimeError: 如果 aweme_id 为 None.
    """
    logger.debug("开始解析作品数据 %s", json.dumps(data, ensure_ascii=False))

    aweme_id = data.get("aweme_id")
    if aweme_id is None:
        raise RuntimeError("无效的作品数据, aweme_id 为 None")

    description = data.get("desc")

    bookmark_count = data.get("statistics", {}).get("collect_count")

    like_count = data.get("statistics", {}).get("digg_count")

    comment_count = data.get("statistics", {}).get("comment_count")

    play_count = data.get("statistics", {}).get("play_count")

    share_count = data.get("statistics", {}).get("share_count")

    download_count = data.get("statistics", {}).get("download_count")

    share_url = data.get("share_url")

    cover_urls = data.get("video", {}).get("cover", {}).get("url_list")

    video_urls = {}
    bit_rates = data.get("video", {}).get("bit_rate", [])
    for bit_rate in bit_rates:
        play_addr = bit_rate.get("play_addr", {})
        width = play_addr.get("width")
        if width is None:
            continue
        url_list = play_addr.get("url_list", [])
        if width not in video_urls:
            video_urls[width] = []
        video_urls[width].extend(url_list)
    if not video_urls:
        video_urls = None

    music_title = data.get("music", {}).get("title")

    music_author = data.get("music", {}).get("author")

    music_urls = data.get("music", {}).get("play_url", {}).get("url_list")
    if not music_urls:
        music_urls = None

    return TikTokAweme(
        original_json_data=data,
        aweme_id=aweme_id,
        description=description,
        bookmark_count=bookmark_count,
        like_count=like_count,
        comment_count=comment_count,
        play_count=play_count,
        share_count=share_count,
        download_count=download_count,
        share_url=share_url,
        cover_urls=cover_urls,
        video_urls=video_urls,
        music_title=music_title,
        music_author=music_author,
        music_urls=music_urls,
    )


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
        keyword = args.keyword
        count = args.count
        sort_type = args.sort_type
        publish_time = args.publish_time
        search_limit = args.search_limit
        each_count = args.each_count

        logger.info(
            "开始搜索 tiktok 视频, keyword: %s, count: %d, sort_type: %d, publish_time: %d, search_limit: %d, each_count: %d",
            keyword,
            count,
            sort_type,
            publish_time,
            search_limit,
            each_count,
        )

        offset = 0
        video_search_result = []
        video_search_result_aweme_ids = []
        search_count = 0

        url = "https://api.tikhub.io/api/v1/tiktok/app/v3/fetch_video_search_result"
        params = {
            "keyword": keyword,
            "count": each_count,
            "sort_type": sort_type,
            "publish_time": publish_time,
            "offset": offset,
        }

        while search_count < search_limit and len(video_search_result) < count:
            logger.info(
                "请求 TikHub API, keyword: %s, count: %d, sort_type: %d, publish_time: %d, offset: %d",
                keyword,
                each_count,
                sort_type,
                publish_time,
                offset,
            )
            response = utils.tikhub_utils.session.get(url, params=params)
            if response.status_code != 200:
                logger.error("请求 TikHub API 失败, 状态码: %d", response.status_code)
                break
            response = response.json()
            offset = response["data"]["cursor"]
            repeat = True
            for data in response["data"]["data"]:
                try:
                    aweme = _tiktok_parse_aweme(data["aweme_info"])
                    if aweme.aweme_id in video_search_result_aweme_ids:
                        logger.info(
                            "已存在的作品 ID: %s, 跳过",
                            aweme.aweme_id,
                        )
                        continue
                    video_search_result_aweme_ids.append(aweme.aweme_id)
                    video_search_result.append(aweme)
                    repeat = False
                except Exception as e:
                    logger.error("解析 TikTok 作品数据失败: %s", e)
            if repeat:
                logger.info("返回的数据全部重复, 可能已搜索完所有可用视频, 退出")
                break

        logger.info("搜索完成, 共找到 %d 个视频", len(video_search_result))

        results = []
        for result in video_search_result:
            # 上传原始 JSON 到 OSS
            original_json_data_oss_path = (
                f"toolbox/search_tiktok_video/{task_id}/json/{result.aweme_id}.json"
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
                    video_oss_path = f"toolbox/search_tiktok_video/{task_id}/video/{video_local_path}"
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
            if result.cover_urls:
                success = False
                for cover_url in result.cover_urls:
                    cover_local_path = utils.download_utils.download(
                        url=cover_url,
                        file_basename=str(result.aweme_id),
                    )
                    if cover_local_path is None:
                        continue
                    cover_oss_path = f"toolbox/search_tiktok_video/{task_id}/cover/{cover_local_path}"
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
            if result.music_urls:
                success = False
                for music_url in result.music_urls:
                    music_local_path = utils.download_utils.download(
                        url=music_url,
                        file_basename=str(result.aweme_id),
                    )
                    if music_local_path is None:
                        continue
                    music_oss_path = f"toolbox/search_tiktok_video/{task_id}/music/{music_local_path}"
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
                SearchTikTokVideoTable(
                    task_id=task_id,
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
            insert_stmt = insert(SearchTikTokVideoTable).values(
                task_id=task_id,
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
            tool="search_tiktok_video",
            status="success",
            message="运行成功",
            request_body=args,
            result_body=SearchTikTokVideoResult(aweme_infos=results),
        )
    except Exception as e:
        logger.error("任务 %s 运行失败: %s", task_id, e)
        update_task(
            task_id=task_id,
            tool="search_tiktok_video",
            status="failed",
            message=f"运行失败: {e}",
            request_body=args,
            result_body=None,
        )
