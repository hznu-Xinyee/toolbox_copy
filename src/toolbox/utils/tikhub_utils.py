"""TikHub 常用操作"""

import json
import logging
import re

from pydantic import BaseModel
from requests import Session
from requests.adapters import HTTPAdapter

from toolbox.config.tikhub_config import TikHubConfig

logger = logging.getLogger(__name__)


class TikTokUser(BaseModel):
    """TikTok 用户信息.

    Attributes:
        original_json_data (dict): 原始 JSON 数据.
        uid (str | None): 用户 UID.
        sec_uid (str | None): 用户 Sec UID.
        unique_id (str | None): 用户 ID.
        nickname (str | None): 昵称.
        signature (str | None): 个性签名.
        avatar_urls (dict[int, list[str]] | None): 用户头像链接.
            key 为头像尺寸, value 为链接列表.
        follower_count (int | None): 粉丝数.
        following_count (int | None): 关注数.
        aweme_count (int | None): 作品数.
    """

    original_json_data: dict

    uid: str | None = None
    sec_uid: str | None = None
    unique_id: str | None = None

    nickname: str | None = None
    signature: str | None = None
    avatar_urls: dict[int, list[str]] | None = None

    follower_count: int | None = None
    following_count: int | None = None
    aweme_count: int | None = None


class TikTokAweme(BaseModel):
    """TikTok 作品信息.

    Attributes:
        original_json_data (dict): 原始 JSON 数据
        aweme_id (str | None): 作品 ID.
        author (TikTokUser | None): 作者信息.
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
    author: TikTokUser | None = None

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

    def _tiktok_parse_user(self, data: dict) -> TikTokUser:
        """解析 TikTok 用户数据

        Args:
            data (dict): TikTok 用户数据.

        Returns:
            TikTokUser: TikTok 用户对象.

        Raises:
            RuntimeError: 如果 uid, sec_uid 和 unique_id 均为 None.
        """
        logger.debug("开始解析用户数据 %s", json.dumps(data, ensure_ascii=False))

        uid = data.get("uid")

        sec_uid = data.get("sec_uid")

        unique_id = data.get("unique_id")

        if uid is None and sec_uid is None and unique_id is None:
            raise RuntimeError("无效的用户数据, uid 和 sec_uid 和 unique_id 均为 None")

        nickname = data.get("nickname")

        signature = data.get("signature")

        avatar_urls = {}
        avatar_keys = [it for it in data.keys() if it.startswith("avatar_")]
        for avatar_key in avatar_keys:
            avatar_key_obj = data[avatar_key]
            if not isinstance(avatar_key_obj, dict):
                continue
            url_list = avatar_key_obj.get("url_list")
            if not isinstance(url_list, list):
                continue
            for avatar_url in url_list:
                avatar_size_strs = re.findall(
                    r"tiktokx-cropcenter-q:(.+?):", avatar_url
                )
                avatar_size = [int(it) for it in avatar_size_strs if it.isdigit()]
                avatar_size = avatar_size[0] if avatar_size else 0
                if avatar_size not in avatar_urls:
                    avatar_urls[avatar_size] = []
                avatar_urls[avatar_size].append(avatar_url)
        if not avatar_urls:
            avatar_urls = None
            logger.debug("未找到用户头像链接, avatar_urls 为空")

        follower_count = data.get("follower_count")

        following_count = data.get("following_count")

        aweme_count = data.get("aweme_count")

        return TikTokUser(
            original_json_data=data,
            uid=uid,
            sec_uid=sec_uid,
            unique_id=unique_id,
            nickname=nickname,
            signature=signature,
            avatar_urls=avatar_urls,
            follower_count=follower_count,
            following_count=following_count,
            aweme_count=aweme_count,
        )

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

        author = None
        if isinstance(data.get("author"), dict):
            try:
                author = self._tiktok_parse_user(data["author"])
            except Exception as e:
                logger.debug("未能解析作者信息: %s", e)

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
            author=author,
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

    def tiktok_search_video(
        self,
        keyword: str,
        count: int,
        sort_type: int = 1,
        publish_time: int = 0,
        search_limit: int = 20,
        each_count: int = 20,
    ) -> list[TikTokAweme]:
        """搜索 TikTok 作品

        Args:
            keyword (str): 关键词.
            count (int): 数量.
            sort_type (int, optional): 排序. Defaults to 1.
                - 0: 相关度
                - 1: 最多点赞
            publish_time (int, optional): 发布时间. Defaults to 0.
                - 0: 不限制
                - 1: 最近一天
                - 7: 最近一周
                - 30: 最近一个月
                - 90: 最近三个月
                - 180: 最近半年
            search_limit (int, optional): 最多请求次数, 防止死循环. Defaults to 20.
            each_count (int, optional): 每次请求搜索次数. Defaults to 20.

        Returns:
            list[TikTokAweme]: TikTok 作品搜索结果.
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
                break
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
        return video_search_result[:count]
