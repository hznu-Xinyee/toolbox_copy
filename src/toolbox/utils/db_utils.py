"""数据库常用操作"""

import logging

from sqlmodel import create_engine, Session

from toolbox.config.db_config import DBConfig

logger = logging.getLogger(__name__)


class DBUtils:
    """数据库工具类"""

    def __init__(self, config: DBConfig) -> None:
        self.engine = create_engine(config.url)

    def get_session(self) -> Session:
        """获取数据库会话"""

        return Session(self.engine)
