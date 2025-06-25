"""爆款广告爬虫"""

from toolbox.tools.common import get_utils, update_task_db
import json
import logging
from requests import Session
from requests.adapters import HTTPAdapter
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class CollectAdRequestBody(BaseModel):
    """爆款广告爬取请求体

    Attributes:
        task_id (str): 任务 ID.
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
    """

    task_id: str
    keyword: str
    count: int
    sort_type: int = 1
    publish_time: int = 0
    search_limit: int = 20
    each_count: int = 20


def collect_ad(args: CollectAdRequestBody) -> dict:
    """爆款视频爬取

    Args:
        args (dict): 请求体.
            包括以下字段:
            - task_id (str): 任务 ID.
            - keyword (str): 关键词.
            - count (int): 数量.
            - sort_type (int, optional): 排序. Defaults to 1.
                - 0: 相关度
                - 1: 最多点赞
            - publish_time (int, optional): 发布时间. Defaults to 0.
                - 0: 不限制
                - 1: 最近一天
                - 7: 最近一周
                - 30: 最近一个月
                - 90: 最近三个月
                - 180: 最近半年
            - search_limit (int, optional): 最多请求次数, 防止死循环. Defaults to 20.
            - each_count (int, optional): 每次请求搜索次数. Defaults to 20.
            示例:
            {
                "task_id": "fba33efc-3632-4237-b90a-1659e0d9af1c",
                "keyword": "dr.bio",
                "count": 10,
                "sort_type": 1,
                "publish_time": 0,
            }
        utils (Utils): 常用操作工具.

    Returns:
        dict: 返回结果字典
            包含以下字段:
            - code (int): 状态码.
            - message (str): 信息.
            示例:
            {
                "code": 200,
                "message": "运行成功"
            }
    """
    try:
        utils = get_utils()
    except Exception as e:
        return {
            "code": 500,
            "message": f"获取常用操作工具失败: {e}",
        }

    task_id = args.task_id

    try:
        keyword = args.keyword
        count = args.count
        sort_type = args.sort_type
        publish_time = args.publish_time
        search_limit = args.search_limit
        each_count = args.each_count

        results = utils.tikhub_utils.tiktok_search_video(
            keyword=keyword,
            count=count,
            sort_type=sort_type,
            publish_time=publish_time,
            search_limit=search_limit,
            each_count=each_count,
        )

        download_adapter = HTTPAdapter(max_retries=3)
        download_session = Session()
        download_session.mount("https://", download_adapter)
        download_session.mount("http://", download_adapter)

        for result in results:
            # 上传原始 JSON 到 OSS
            original_json_data_oss_path = (
                f"toolbox/collect_ad/{task_id}/json/{result.aweme_id}.json"
            )
            original_json_data_local_path = f"{result.aweme_id}.json"
            with open(original_json_data_local_path, "w", encoding="utf-8") as f:
                f.write(
                    json.dumps(result.original_json_data, ensure_ascii=False, indent=4)
                )
            utils.aliyun_oss_utils.upload(
                local_path=original_json_data_local_path,
                key=original_json_data_oss_path,
            )

            # 上传视频到 OSS
            video_oss_path = None
            if result.video_urls:
                widths = list(result.video_urls.keys())
                download_width = max([width for width in widths if width <= 1080])
                video_urls = result.video_urls[download_width]
                video_oss_path = (
                    f"toolbox/collect_ad/{task_id}/video/{result.aweme_id}.mp4"
                )
                video_local_path = f"{result.aweme_id}.mp4"
                success = False
                for video_url in video_urls:
                    with download_session.get(video_url) as response:
                        if response.status_code != 200:
                            continue
                        with open(video_local_path, "wb") as video_file:
                            video_file.write(response.content)
                    utils.aliyun_oss_utils.upload(
                        local_path=video_local_path,
                        key=video_oss_path,
                    )
                    success = True
                    break
                if not success:
                    logger.warning("未能下载视频 %s, 跳过该视频的上传", result.aweme_id)
                    video_oss_path = None
                    continue

            # 上传封面到 OSS
            cover_oss_path = None
            if result.cover_urls:
                cover_oss_path = (
                    f"toolbox/collect_ad/{task_id}/cover/{result.aweme_id}.jpg"
                )
                cover_local_path = f"{result.aweme_id}.jpg"
                success = False
                for cover_url in result.cover_urls:
                    with download_session.get(cover_url) as response:
                        if response.status_code != 200:
                            continue
                        with open(cover_local_path, "wb") as cover_file:
                            cover_file.write(response.content)
                    utils.aliyun_oss_utils.upload(
                        local_path=cover_local_path,
                        key=cover_oss_path,
                    )
                    success = True
                    break
                if not success:
                    logger.warning("未能下载封面 %s, 跳过该视频的上传", result.aweme_id)
                    cover_oss_path = None

            # 插入到数据库
            operation = """
INSERT INTO montage_marketing.collected_ads
(task_id, aweme_id, original_json_data_oss_path, description, bookmark_count, like_count, comment_count, play_count, share_count, download_count, share_url, cover_oss_path, video_oss_path)
VALUES(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
"""
            params = (
                task_id,
                result.aweme_id,
                original_json_data_oss_path,
                result.description,
                result.bookmark_count,
                result.like_count,
                result.comment_count,
                result.play_count,
                result.share_count,
                result.download_count,
                result.share_url,
                cover_oss_path,
                video_oss_path,
            )
            utils.mysql_utils.execute(operation, params)

        return update_task_db(task_id, 200, "运行成功", utils)
    except Exception as e:
        return update_task_db(task_id, 500, f"运行失败: {e}", utils)
