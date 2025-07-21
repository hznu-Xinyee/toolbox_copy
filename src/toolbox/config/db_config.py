"""数据库配置"""

from pydantic import BaseModel


class DBConfig(BaseModel):
    """数据库配置

    Attributes:
        url (str): 数据库连接 URL
    """

    url: str
