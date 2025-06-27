"""常用操作"""

import json
import logging
import os

import requests
from pydantic import BaseModel

from toolbox.config.config import Config
from toolbox.utils.utils import Utils

logger = logging.getLogger(__name__)


def get_utils():
    """获取常用操作工具

    Args:
        token (str): 令牌
    """
    config_url = os.environ.get("CONFIG_URL", None)
    token = os.environ.get("TOKEN", None)
    if not config_url or not token:
        logger.info("未找到 CONFIG_URL 与 TOKEN 变量, 将从 config.json 中加载配置")
        with open("config.json", "r", encoding="utf-8") as f:
            config_dict = json.load(f)
    else:
        logger.info("从环境变量 CONFIG_URL 与 TOKEN 中加载配置")
        headers = {
            "Authorization": f"Bearer {token}",
        }
        config_dict = requests.get(config_url, headers=headers).json()
    config = Config.model_validate(config_dict)
    utils = Utils(config)

    return utils


def update_task_db(
    task_id: str,
    tool: str,
    code: int,
    message: str,
    request_body: BaseModel,
    utils: Utils,
) -> dict:
    """更新任务数据库状态

    Args:
        task_id (str): 任务 ID
        tool (str): 任务所调用的工具
        code (int): 状态码
        message (str): 信息
        request_body (BaseModel): 请求体
        utils (Utils): 常用操作工具

    Returns:
        dict: 返回结果字典
            包含以下字段:
            - task_id (str): 任务 ID
            - code (int): 状态码
            - message (str): 信息
    """
    operation = """
INSERT INTO task
(task_id, tool, code, message, request_body)
values (%s, %s, %s, %s, %s);
"""
    params = (
        task_id,
        tool,
        code,
        message,
        request_body.model_dump_json(
            exclude_none=True,
        ),
    )
    utils.mysql_utils.execute(operation, params)
    return {
        "code": code,
        "message": message,
        "request_body": request_body.model_dump(),
    }
