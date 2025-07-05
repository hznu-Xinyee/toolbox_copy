"""常用操作"""

from toolbox.config.config import Config
from toolbox.utils.aliyun_oss_utils import AliyunOSSUtils
from toolbox.utils.download_utils import DownloadUtils
from toolbox.utils.mllm_utils import MLLMUtils
from toolbox.utils.mysql_utils import MySQLUtils
from toolbox.utils.tikhub_utils import TikHubUtils


class Utils:
    """常用操作"""

    def __init__(self, config: Config) -> None:
        """init

        Args:
            config (Config): 配置
        """
        self.aliyun_oss_utils = AliyunOSSUtils(config.aliyun_oss_config)
        self.tikhub_utils = TikHubUtils(config.tikhub_config)
        self.mysql_utils = MySQLUtils(config.mysql_config)
        self.download_utils = DownloadUtils(config.download_config)
        self.mllm_utils = MLLMUtils(gcp_config=config.gcp_config)
