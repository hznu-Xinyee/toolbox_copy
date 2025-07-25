"""常用操作"""

import json
import logging

from toolbox.config.config import Config
from toolbox.utils.aliyun_oss_utils import AliyunOSSUtils
from toolbox.utils.db_utils import DBUtils
from toolbox.utils.download_utils import DownloadUtils
from toolbox.utils.mllm_utils import MLLMUtils
from toolbox.utils.tikhub_utils import TikHubUtils

logger = logging.getLogger(__name__)


class Utils:
    """常用操作"""

    def __init__(self, config: Config) -> None:
        """init

        Args:
            config (Config): 配置
        """
        self.aliyun_oss_utils = AliyunOSSUtils(config.aliyun_oss_config)
        self.tikhub_utils = TikHubUtils(config.tikhub_config)
        self.download_utils = DownloadUtils()
        self.mllm_utils = MLLMUtils(config.gcp_config)
        self.db_utils = DBUtils(config.db_config)


def get_utils() -> Utils:
    """获取常用操作工具

    Returns:
        Utils: 常用操作工具
    """
    with open("config.json", "r", encoding="utf-8") as f:
        config_dict = json.load(f)
    utils = Utils(Config.model_validate(config_dict))
    logger.info("已获取常用操作工具")
    return utils


utils = get_utils()
