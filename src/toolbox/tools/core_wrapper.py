"""Core Wrapper"""

import json
import logging

import requests

from toolbox.tools.common import (
    ToolboxRequestBody,
    ToolboxResponseBody,
    toolbox_update,
    toolbox_init,
)

logger = logging.getLogger(__name__)


class CoreWrapperRequestBody(ToolboxRequestBody):
    """Core Wrapper 请求体

    Attributes:
        core_fc_url (str): Core FC URL
        args (dict): 请求参数, 透传给 core.
    """

    core_fc_url: str
    args: dict


def core_wrapper(args: CoreWrapperRequestBody) -> ToolboxResponseBody:
    """Core Wrapper

    Args:
        args (CoreWrapperRequestBody): 请求体

    Returns:
        ToolboxResponseBody: 工具箱响应体
    """
    init_result = toolbox_init(args)
    if isinstance(init_result, ToolboxResponseBody):
        return init_result
    task_id, utils = init_result

    api_removed_args = args.copy()
    api_removed_args.args = api_removed_args.args.get("task_config", {})

    toolbox_update(
        task_id=task_id,
        tool="core_wrapper",
        code=202,
        message="任务正在处理",
        request_body=api_removed_args,
        utils=utils,
    )

    try:
        core_fc_url = args.core_fc_url
        response = requests.get(
            url=core_fc_url,
            data=json.dumps(args.args, ensure_ascii=False, indent=4),
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"状态码: {response.status_code}, 响应内容: {response.text}"
            )
        return toolbox_update(
            task_id=task_id,
            tool="core_wrapper",
            code=200,
            message="Core FC 请求成功",
            request_body=api_removed_args,
            utils=utils,
        )
    except Exception as e:
        logger.error(f"Core FC 请求失败: {e}")
        return toolbox_update(
            task_id=task_id,
            tool="core_wrapper",
            code=500,
            message=f"Core FC 请求失败: {e}",
            request_body=api_removed_args,
            utils=utils,
        )
