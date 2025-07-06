"""TikHub 常用操作"""

import logging

from requests import Session
from requests.adapters import HTTPAdapter

from toolbox.config.tikhub_config import TikHubConfig

logger = logging.getLogger(__name__)


class TikHubUtils:
    """TikHub 常用操作"""

    def __init__(self, tikhub_config: TikHubConfig) -> None:
        """init

        Args:
            tikhub_config (TikHubConfig): TikHub 配置.
        """
        self.adapter = HTTPAdapter(max_retries=tikhub_config.max_retries)

        self.session = Session()
        self.session.headers.update(
            {"Authorization": f"Bearer {tikhub_config.api_key}"}
        )
        self.session.mount("https://", self.adapter)
        self.session.mount("http://", self.adapter)
