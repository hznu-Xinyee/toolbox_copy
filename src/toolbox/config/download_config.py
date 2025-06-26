"""下载配置"""

from pydantic import BaseModel


class DownloadConfig(BaseModel):
    """下载配置

    Attributes:
        http_proxy (str): http 代理
        https_proxy (str): https 代理
        max_retries (int): 最大重试次数
    """

    http_proxy: str
    https_proxy: str
    max_retries: int
