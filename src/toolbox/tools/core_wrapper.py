"""Core Wrapper"""

import json
import logging

import requests
from pydantic import BaseModel, Field

from toolbox.tools.common import (
    ToolboxFCRequest,
    update_task,
)

logger = logging.getLogger(__name__)


class CoreWrapperRequest(BaseModel):
    """Core Wrapper 请求体"""

    core_fc_url: str = Field(description="Core FC URL")
    args: dict = Field(description="请求参数, 透传给 core")


class CoreWrapperFCRequest(ToolboxFCRequest, CoreWrapperRequest):
    pass


class CoreWrapperResult(BaseModel):
    """Core Wrapper 结果体"""

    success: bool = Field(default=False)


def core_wrapper(args: CoreWrapperFCRequest) -> None:
    """Core Wrapper

    Args:
        args (CoreWrapperFCRequest): 请求体
    """
    task_id = args.task_id

    api_removed_args = args.copy()
    api_removed_args.args = api_removed_args.args.get("task_config", {})

    update_task(
        task_id=task_id,
        tool="core_wrapper",
        status="processing",
        message="任务正在处理",
        request_body=api_removed_args,
        result_body=None,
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
        update_task(
            task_id=task_id,
            tool="core_wrapper",
            status="success",
            message="Core FC 请求成功",
            request_body=api_removed_args,
            result_body=CoreWrapperResult(success=True),
        )
    except Exception as e:
        logger.error(f"Core FC 请求失败: {e}")
        update_task(
            task_id=task_id,
            tool="core_wrapper",
            status="failed",
            message=f"Core FC 请求失败: {e}",
            request_body=api_removed_args,
            result_body=CoreWrapperResult(success=False),
        )
