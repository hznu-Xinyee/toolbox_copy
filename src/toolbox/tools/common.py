"""常用操作"""

import logging
from typing import Literal
import uuid

from pydantic import BaseModel, Field
from sqlmodel import insert, select, update

from toolbox.models.database.task import TaskTable
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)


class ToolboxFCRequest(BaseModel):
    """工具箱请求体"""

    task_id: str = Field(description="任务 ID, 格式为 uuid")


def update_task(
    task_id: str,
    tool: str,
    status: Literal["pending", "processing", "success", "failed"],
    message: str,
    request_body: BaseModel,
    result_body: BaseModel | None = None,
):
    """更新任务状态

    Args:
        task_id (str): 任务 ID
        tool (str): 任务所调用的工具
        status (Literal): 任务状态
        message (str): 信息
        request_body (BaseModel): 请求体
        result_body (BaseModel | None): 结果体
    """
    select_stmt = select(TaskTable).where(TaskTable.task_id == uuid.UUID(task_id))
    with utils.db_utils.get_session() as session:
        result = session.execute(select_stmt).first()
    if result:
        logger.info(f"任务 {task_id} 已存在, 更新状态")
        update_stmt = (
            update(TaskTable)
            .where(TaskTable.task_id == uuid.UUID(task_id))
            .values(
                status=status,
                message=message,
                request_body=request_body.model_dump(exclude_none=True),
                result_body=result_body.model_dump(exclude_none=True)
                if result_body
                else None,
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
            status=status,
            message="任务正在处理",
            request_body=request_body.model_dump(exclude_none=True),
            result_body=result_body.model_dump(exclude_none=True)
            if result_body
            else None,
        )
        with utils.db_utils.get_session() as session:
            session.execute(insert_stmt)
            session.commit()
