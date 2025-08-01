"""TikHub 常用操作"""

import logging
from typing import Literal

from requests import Session
from requests.adapters import HTTPAdapter

from pydantic import BaseModel
import json
from toolbox.config.tikhub_config import TikHubConfig

logger = logging.getLogger(__name__)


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


class TikHubUtils:
    """TikHub 常用操作"""

    def __init__(self, tikhub_config: TikHubConfig) -> None:
        """init

        Args:
            tikhub_config (TikHubConfig): TikHub 配置.
        """
        self.adapter = HTTPAdapter(max_retries=tikhub_config.max_retries)

        self.session = Session()
        self.session.headers.update(
            {"Authorization": f"Bearer {tikhub_config.api_key}"}
        )
        self.session.mount("https://", self.adapter)
        self.session.mount("http://", self.adapter)

    def tiktok_fetch_one_video(self, aweme_id: str) -> TikTokAweme:
        """获取单个 TikTok 作品信息

        Args:
            aweme_id (str): TikTok 作品 ID.

        Returns:
            TikTokAweme: TikTok 作品对象.
        """
        url = "https://api.tikhub.io/api/v1/tiktok/app/v3/fetch_one_video_v2"
        params = {
            "aweme_id": aweme_id,
        }
        response = self.session.get(url, params=params)
        if response.status_code != 200:
            raise RuntimeError(f"请求 TikHub API 失败, 状态码: {response.status_code}")
        response = response.json()
        result = self._tiktok_parse_aweme(response.get("data", {})[0])
        return result

    def tiktok_fetch_video_search_result(
        self,
        keyword: str,
        count: int,
        sort_type: Literal[0, 1],
        publish_time: Literal[0, 1, 7, 30, 90, 180],
        search_limit: int = 20,
        each_count: int = 20,
    ) -> list[TikTokAweme]:
        """搜索 TikTok 视频

        Args:
            keyword (str): 关键词
            count (int): 搜索数量
            sort_type (Literal[0, 1]): 排序.
                - 0: 相关度
                - 1: 最多点赞
            publish_time (Literal[0, 1, 7, 30, 90, 180]): 发布时间.
                - 0: 不限制
                - 1: 最近一天
                - 7: 最近一周
                - 30: 最近一个月
                - 90: 最近三个月
                - 180: 最近半年
            search_limit (int, optional): 最多请求次数, 防止死循环. Defaults to 20.
            each_count (int, optional): 每次请求搜索次数. Defaults to 20.

        Returns:
            list[TikTokAweme]: 搜索结果列表.
        """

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
            response = self.session.get(url, params=params)
            if response.status_code != 200:
                logger.error("请求 TikHub API 失败, 状态码: %d", response.status_code)
                raise RuntimeError(
                    f"请求 TikHub API 失败, 状态码: {response.status_code}"
                )
            response = response.json()
            offset = response["data"]["cursor"]
            repeat = True
            for data in response["data"]["data"]:
                try:
                    aweme = self._tiktok_parse_aweme(data["aweme_info"])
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
        return video_search_result

    def _tiktok_parse_aweme(self, data: dict) -> TikTokAweme:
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
