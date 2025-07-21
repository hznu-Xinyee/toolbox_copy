"""常用操作"""

import json
import logging
import uuid

from pydantic import BaseModel, Field
from sqlmodel import select, insert, update

from toolbox.config.config import Config
from toolbox.models.database.task import TaskTable
from toolbox.utils.utils import Utils

logger = logging.getLogger(__name__)


class ToolboxRequestBody(BaseModel):
    """工具箱请求体

    Attributes:
        task_id (str): 任务 ID, 若未提供则自动生成一个 UUID
        user_id (int | None): 用户 ID, 默认为 None
    """

    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: int | None = None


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

        with open("config.json", "r", encoding="utf-8") as f:
            config_dict = json.load(f)
        utils = Utils(Config.model_validate(config_dict))
        logger.info("已获取常用操作工具")

        return (task_id, utils)
    except Exception as e:
        logger.error(f"初始化失败: {e}")
        return ToolboxResponseBody(
            code=500,
            message=str(e),
            request_body=args.model_dump(),
        )


def toolbox_update(
    tool: str,
    code: int,
    message: str,
    request_body: BaseModel,
    utils: Utils,
) -> ToolboxResponseBody:
    """更新任务状态

    Args:
        tool (str): 任务所调用的工具
        code (int): 状态码
        message (str): 信息
        request_body (BaseModel): 请求体
        utils (Utils): 常用操作工具

    Returns:
        ToolboxResponse: 工具箱响应体
    """
    task_id = getattr(request_body, "task_id", "")
    select_stmt = select(TaskTable).where(TaskTable.task_id == uuid.UUID(task_id))
    with utils.db_utils.get_session() as session:
        result = session.execute(select_stmt).first()
    if result:
        logger.info(f"任务 {task_id} 已存在, 更新状态")
        update_stmt = (
            update(TaskTable)
            .where(TaskTable.task_id == uuid.UUID(task_id))
            .values(
                code=code,
                message=message,
                request_body=request_body.model_dump(exclude_none=True),
            )
        )
        with utils.db_utils.get_session() as session:
            session.execute(update_stmt)
            session.commit()
    else:
        logger.info(f"任务 {task_id} 不存在, 创建新任务")
        insert_stmt = insert(TaskTable).values(
            task_id=uuid.UUID(task_id),
            tool=tool,
            code=202,
            message="任务正在处理",
            request_body=request_body.model_dump(exclude_none=True),
        )
        with utils.db_utils.get_session() as session:
            session.execute(insert_stmt)
            session.commit()
    return ToolboxResponseBody(
        code=code,
        message=message,
        request_body=request_body.model_dump(),
    )
