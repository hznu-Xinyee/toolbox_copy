"""获取视频下载链接"""

import json
import logging
import os

import pandas as pd

from toolbox.tools.common import (
    ToolboxRequestBody,
    ToolboxResponseBody,
    toolbox_update,
    toolbox_init,
)

logger = logging.getLogger(__name__)


class GetVideoLinkRequestBody(ToolboxRequestBody):
    """获取视频下载链接请求体

    Attributes:
        oss_path (str): OSS 路径, 例如: "path/to/video.mp4"
        expires (int): 链接有效期, 单位为秒
        recursive (bool): 是否递归搜索目录下的所有文件
    """

    oss_path: str
    expires: int
    recursive: bool


def get_video_link(args: GetVideoLinkRequestBody) -> ToolboxResponseBody:
    """获取视频下载链接

    Args:
        args (GetVideoLinkRequestBody): 请求体

    Returns:
        ToolboxResponseBody: 工具箱响应体
    """
    init_result = toolbox_init(args)
    if isinstance(init_result, ToolboxResponseBody):
        return init_result
    task_id, utils = init_result

    toolbox_update(
        task_id=task_id,
        tool="get_video_link",
        code=202,
        message="任务正在处理",
        request_body=args,
        utils=utils,
    )

    try:
        video_oss_paths = [
            it
            for it in utils.aliyun_oss_utils.expand_keys(args.oss_path, args.recursive)
            if it.lower().endswith(
                (
                    ".mp4",
                    ".avi",
                    ".mov",
                    ".mkv",
                    ".flv",
                    ".wmv",
                    ".webm",
                )
            )
        ]
        results = []
        df = pd.DataFrame(
            columns=[
                "视频文件名",
                "视频 OSS 路径",
                "视频下载链接",
            ]
        )
        for it in video_oss_paths:
            url = utils.aliyun_oss_utils.get_url(key=it, expires=args.expires)
            filename = os.path.basename(it)
            results.append(
                {
                    "filename": filename,
                    "full_oss_path": it,
                    "download_url": url,
                }
            )
            df.loc[len(df)] = [filename, it, url]
        xlsx_filename = f"{task_id}.xlsx"
        csv_filename = f"{task_id}.csv"
        df.to_excel(xlsx_filename)
        df.to_csv(csv_filename)

        utils.aliyun_oss_utils.upload(
            local_path=xlsx_filename,
            key=f"toolbox/get_video_link/{task_id}/{xlsx_filename}",
        )
        xlsx_download_link = utils.aliyun_oss_utils.get_url(
            key=f"toolbox/get_video_link/{task_id}/{xlsx_filename}",
            expires=args.expires,
        )

        utils.aliyun_oss_utils.upload(
            local_path=csv_filename,
            key=f"toolbox/get_video_link/{task_id}/{csv_filename}",
        )
        csv_download_link = utils.aliyun_oss_utils.get_url(
            key=f"toolbox/get_video_link/{task_id}/{csv_filename}",
            expires=args.expires,
        )

        result_str = json.dumps(
            results,
            ensure_ascii=False,
        )
        operation = """
INSERT INTO get_video_link
(task_id, result, xlsx_download_link, csv_download_link)
VALUES (%s, %s, %s, %s)
"""
        params = (
            task_id,
            result_str,
            xlsx_download_link,
            csv_download_link,
        )
        utils.mysql_utils.execute(operation, params)

        logger.info(f"任务 {task_id} 运行成功")
        return toolbox_update(
            task_id=task_id,
            tool="get_video_link",
            code=200,
            message="运行成功",
            request_body=args,
            utils=utils,
        )

    except Exception as e:
        logger.exception("获取视频下载链接失败")
        return toolbox_update(
            task_id=task_id,
            tool="get_video_link",
            code=500,
            message=f"获取视频下载链接失败: {e}",
            request_body=args,
            utils=utils,
        )
