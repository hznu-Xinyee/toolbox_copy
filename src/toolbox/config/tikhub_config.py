"""TikHub 配置"""

from pydantic import BaseModel


class TikHubConfig(BaseModel):
    """TikHubConfig 配置

    Attributes:
        api_key (str): API Key
        max_retries (int): 最大重试次数, 默认为 3
    """

    api_key: str
    max_retries: int = 3
