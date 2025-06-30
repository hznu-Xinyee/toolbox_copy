"""常用操作"""

import json
import logging
import os
import uuid

import requests
from pydantic import BaseModel, Field

from toolbox.config.config import Config
from toolbox.utils.utils import Utils

logger = logging.getLogger(__name__)


class ToolboxRequestBody(BaseModel):
    """工具箱请求体

    Attributes:
        task_id (str): 任务 ID, 若未提供则自动生成一个 UUID
    """

    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class ToolboxResponseBody(BaseModel):
    """工具箱响应体

    Attributes:
        code (int): 状态码
        message (str): 信息
        request_body (dict): 请求体
    """

    code: int
    message: str
    request_body: dict


def _toolbox_get_utils() -> Utils:
    """获取常用操作工具

    Returns:
        Utils: 常用操作工具
    """

    try:
        logger.info("尝试在线获取配置")
        config_url = os.environ.get("CONFIG_URL", None)
        token = os.environ.get("TOKEN", None)
        if not config_url or not token:
            raise ValueError("CONFIG_URL 或 TOKEN 环境变量未设置")
        headers = {
            "Authorization": f"Bearer {token}",
        }
        config_dict = requests.get(config_url, headers=headers).json()
        return Utils(Config.model_validate(config_dict))
    except Exception as e:
        logger.warning(f"在线获取配置失败, 将从 config.json 中加载配置: {e}")
        with open("config.json", "r", encoding="utf-8") as f:
            config_dict = json.load(f)
        return Utils(Config.model_validate(config_dict))


def toolbox_init(args: ToolboxRequestBody) -> tuple[str, Utils] | ToolboxResponseBody:
    """初始化, 获取常用操作工具与 task_id

    Args:
        args (ToolboxRequestBody): 请求体.

    Returns:
        tuple[str, Utils] | ToolboxResponseBody:
            返回任务 ID 与常用操作工具.
            如果初始化失败, 返回 ToolboxResponseBody.
    """
    try:
        task_id = args.task_id
        if not task_id:
            raise RuntimeError("非法的任务 ID")
        logger.info(f"已获取任务 ID: {task_id}")

        utils = _toolbox_get_utils()
        logger.info("已获取常用操作工具")

        return (task_id, utils)
    except Exception as e:
        return ToolboxResponseBody(
            code=500,
            message=str(e),
            request_body=args.model_dump(),
        )


def toolbox_update(
    task_id: str,
    tool: str,
    code: int,
    message: str,
    request_body: BaseModel,
    utils: Utils,
) -> ToolboxResponseBody:
    """更新任务状态

    Args:
        task_id (str): 任务 ID
        tool (str): 任务所调用的工具
        code (int): 状态码
        message (str): 信息
        request_body (BaseModel): 请求体
        utils (Utils): 常用操作工具

    Returns:
        ToolboxResponse: 工具箱响应体
    """
    select_operation = """
SELECT * FROM task
WHERE task_id = %s;
"""
    select_params = (task_id,)
    select_result = utils.mysql_utils.execute(select_operation, select_params)
    if select_result:
        logger.info(f"任务 {task_id} 已存在, 更新状态")
        update_operation = """
UPDATE task
SET code = %s, message = %s, request_body = %s
WHERE task_id = %s AND tool = %s;
        """
        update_params = (
            code,
            message,
            request_body.model_dump_json(
                exclude_none=True,
            ),
            task_id,
            tool,
        )
        utils.mysql_utils.execute(update_operation, update_params)
    else:
        logger.info(f"任务 {task_id} 不存在, 创建新任务")
        insert_operation = """
INSERT INTO task
(task_id, tool, code, message, request_body)
values (%s, %s, %s, %s, %s);
"""
        insert_params = (
            task_id,
            tool,
            202,
            "任务正在处理",
            request_body.model_dump_json(
                exclude_none=True,
            ),
        )
        utils.mysql_utils.execute(insert_operation, insert_params)
    return ToolboxResponseBody(
        code=code,
        message=message,
        request_body=request_body.model_dump(),
    )
