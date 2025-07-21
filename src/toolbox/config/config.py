"""配置"""

from pydantic import BaseModel

from toolbox.config.aliyun_oss_config import AliyunOSSConfig
from toolbox.config.db_config import DBConfig
from toolbox.config.gcp_config import GCPConfig
from toolbox.config.tikhub_config import TikHubConfig


class Config(BaseModel):
    """配置

    Attributes:
        aliyun_oss_config (AliyunOSSConfig): 阿里云 OSS 配置
        tikhub_config (TikHubConfig): TikHub 配置
        gcp_config (GCPConfig): GCP 配置
    """

    aliyun_oss_config: AliyunOSSConfig
    tikhub_config: TikHubConfig
    gcp_config: GCPConfig
    db_config: DBConfig
