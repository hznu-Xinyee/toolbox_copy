"""MySQL 常用操作"""

import mysql.connector

from toolbox.config.mysql_config import MySQLConfig


class MySQLUtils:
    """MySQL 常用操作"""

    def __init__(self, mysql_config: MySQLConfig) -> None:
        """init

        Args:
            mysql_config (MySQLConfig): MySQL 配置
        """
        self.mysql_config = mysql_config

    def execute(self, operation: str, params: tuple = ()):
        """执行 SQL 语句

        Args:
            operation (str): SQL 语句
            params (tuple, optional): SQL 参数. Defaults to ().
        """
        with mysql.connector.connect(
            user=self.mysql_config.username,
            password=self.mysql_config.password,
            host=self.mysql_config.hostname,
            port=self.mysql_config.port,
            database=self.mysql_config.database,
            connection_timeout=5,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(operation, params)
                result = cursor.fetchall()
                connection.commit()
                return result
