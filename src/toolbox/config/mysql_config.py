"""MySQL 配置"""

from pydantic import BaseModel


class MySQLConfig(BaseModel):
    """MySQL 配置

    Attributes:
        hostname (str): MySQL 服务器主机名
        port (int): MySQL 服务器端口号
        username (str): MySQL 用户名
        password (str): MySQL 密码
        database (str): 要连接的数据库名称
    """

    hostname: str
    port: int
    username: str
    password: str
    database: str
