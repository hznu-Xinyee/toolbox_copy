"""Aliyun OSS 常用操作"""

import logging
import os

import alibabacloud_oss_v2 as oss

from toolbox.config.aliyun_oss_config import AliyunOSSConfig

logger = logging.getLogger(__name__)


class AliyunOSSUtils:
    """Aliyun OSS 常用操作"""

    def __init__(self, aliyun_oss_config: AliyunOSSConfig) -> None:
        """init

        Args:
            aliyun_oss_config (AliyunOSSConfig): OSS 配置
        """
        credentials_provider = oss.credentials.StaticCredentialsProvider(
            access_key_id=aliyun_oss_config.access_key_id,
            access_key_secret=aliyun_oss_config.access_key_secret,
        )
        config = oss.config.load_default()
        config.credentials_provider = credentials_provider
        config.region = aliyun_oss_config.region
        if "FC" in os.environ:
            logger.info("检测到 FC 环境变量, 使用内网接口")
            config.use_internal_endpoint = True
        else:
            logger.info("未检测到 FC 环境变量, 使用公网接口")
        self.client = oss.Client(config)
        self.bucket = aliyun_oss_config.bucket

    def download(self, key: str, local_path: str) -> None:
        """下载到本地

        Args:
            key (str): OSS 文件路径
            local_path (str): 本地路径
        """
        logger.info(f"正在下载 {key} 到 {local_path}")
        self.client.get_object_to_file(
            request=oss.GetObjectRequest(
                bucket=self.bucket,
                key=key,
            ),
            filepath=local_path,
        )
        logger.info(f"已下载 {key} 到 {local_path}")

    def upload(self, local_path: str, key: str) -> None:
        """上传到 OSS

        Args:
            local_path (str): 本地路径
            key (str): OSS 文件路径
        """
        logger.info(f"正在上传 {local_path} 到 {key}")
        self.client.put_object_from_file(
            request=oss.PutObjectRequest(
                bucket=self.bucket,
                key=key,
            ),
            filepath=local_path,
        )
        logger.info(f"已上传 {local_path} 到 {key}")
