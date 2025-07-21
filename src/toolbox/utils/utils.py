"""常用操作"""

from toolbox.config.config import Config
from toolbox.utils.aliyun_oss_utils import AliyunOSSUtils
from toolbox.utils.db_utils import DBUtils
from toolbox.utils.download_utils import DownloadUtils
from toolbox.utils.mllm_utils import MLLMUtils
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
        self.download_utils = DownloadUtils()
        self.mllm_utils = MLLMUtils(config.gcp_config)
        self.db_utils = DBUtils(config.db_config)
