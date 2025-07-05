"""Aliyun OSS 常用操作"""

import datetime
import logging
import os
import time
import tempfile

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
        logger.info("开始下载 %s 到 %s", key, local_path)
        start_time = time.time()
        self.client.get_object_to_file(
            request=oss.GetObjectRequest(
                bucket=self.bucket,
                key=key,
            ),
            filepath=local_path,
        )
        elapsed_time = time.time() - start_time
        file_size = os.path.getsize(local_path) / (1024 * 1024)
        mbps = file_size / elapsed_time if elapsed_time > 0 else 0
        logger.info(
            "已下载 %s 到 %s, 文件大小 %.3f MB, 用时: %.2f s, 下载速度: %.2f MB/s",
            key,
            local_path,
            file_size,
            elapsed_time,
            mbps,
        )

    def upload(
        self,
        local_path: str,
        key: str,
        acl: str | None = None,
    ) -> None:
        """上传到 OSS

        Args:
            local_path (str): 本地路径
            key (str): OSS 文件路径
            acl (str | None, optional): 访问权限, 可选值如下:
                - default: 继承存储空间访问权限
                - private: 私有
                - public-read: 公共读
                - public-read-write: 公共读写
                默认为 None, 不设置访问权限.
        """
        logger.info("开始上传 %s 到 %s", local_path, key)
        start_time = time.time()
        self.client.put_object_from_file(
            request=oss.PutObjectRequest(
                bucket=self.bucket,
                key=key,
                acl=acl,
            ),
            filepath=local_path,
        )
        elapsed_time = time.time() - start_time
        file_size = os.path.getsize(local_path) / (1024 * 1024)
        mbps = file_size / elapsed_time if elapsed_time > 0 else 0
        logger.info(
            "已上传 %s 到 %s, 访问权限: %s, 文件大小 %.3f MB, 用时: %.2f s, 上传速度: %.2f MB/s",
            local_path,
            key,
            acl if acl else "default",
            file_size,
            elapsed_time,
            mbps,
        )

    def upload_string(
        self,
        content: str,
        key: str,
        content_type: str = "text/plain",
        acl: str | None = None,
    ) -> None:
        """上传字符串内容到 OSS（通过本地临时文件）

        Args:
            content (str): 要上传的字符串内容
            key (str): OSS 文件路径
            content_type (str, optional): 内容类型, 默认为 "text/plain"
            acl (str | None, optional): 访问权限, 可选值如下:
                - default: 继承存储空间访问权限
                - private: 私有
                - public-read: 公共读
                - public-read-write: 公共读写
                默认为 None, 不设置访问权限.
        """
        logger.info("开始上传字符串内容到 %s（通过本地临时文件）", key)
        start_time = time.time()
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".json", mode="w", encoding="utf-8"
        ) as tmp_file:
            tmp_file.write(content)
            tmp_file_path = tmp_file.name
        try:
            self.upload(tmp_file_path, key, acl=acl)
        finally:
            os.remove(tmp_file_path)
        elapsed_time = time.time() - start_time
        content_size = len(content.encode("utf-8")) / (1024 * 1024)
        mbps = content_size / elapsed_time if elapsed_time > 0 else 0
        logger.info(
            "已上传字符串内容到 %s, 访问权限: %s, 内容大小 %.3f MB, 用时: %.2f s, 上传速度: %.2f MB/s",
            key,
            acl if acl else "default",
            content_size,
            elapsed_time,
            mbps,
        )

    def get_url(self, key: str, expires: int = 3600) -> str:
        """获取 OSS 文件的临时下载链接

        Args:
            key (str): OSS 文件路径
            expires (int, optional): 链接有效期, 单位为秒, 默认为 3600 秒

        Returns:
            str: 临时下载链接
        """
        logger.info(f"开始获取 {key} 的临时下载链接, 有效期 {expires} 秒")
        try:
            pre_result = self.client.presign(
                request=oss.GetObjectRequest(
                    bucket=self.bucket,
                    key=key,
                ),
                expires=datetime.timedelta(seconds=expires),
            )
            logger.info(
                f"已获取 {key} 的临时下载链接: {pre_result.url}, 有效期至 {pre_result.expiration.strftime('%Y-%m-%dT%H:%M:%S.000Z')}",
            )
            return pre_result.url
        except Exception as e:
            raise RuntimeError(f"获取 {key} 的临时下载链接失败: {e}") from e

    def set_acl(self, key: str, acl: str) -> None:
        """设置文件访问权限

        Args:
            key (str): OSS 文件路径
            acl (str): 访问权限, 可选值如下:
                - default: 继承存储空间访问权限
                - private: 私有
                - public-read: 公共读
                - public-read-write: 公共读写

        Raises:
            RuntimeError: 设置访问权限失败
        """
        logger.info("开始设置 %s 的访问权限为 %s", key, acl)
        try:
            result = self.client.put_object_acl(
                request=oss.PutObjectAclRequest(
                    bucket=self.bucket,
                    key=key,
                    acl=acl,
                )
            )
            if result.status_code == 200:
                logger.info("已设置 %s 的访问权限为 %s", key, acl)
            else:
                raise RuntimeError(f"状态码不是 200: {result}")
        except Exception as e:
            logger.error(f"设置 {key} 为 {acl} 的访问权限失败: {e}")
            raise RuntimeError(f"设置 {key} 为 {acl} 的访问权限失败: {e}") from e

    def expand_keys(
        self,
        key: str,
        recursive: bool = False,
        except_words: list[str] = ["ice-generated"],
    ) -> list[str]:
        """将 OSS 文件夹路径转换为完整的文件路径列表

        Args:
            key (str): OSS 文件夹路径
            recursive (bool): 是否递归展开, 默认为 False
            except_words (list[str]): 排除的文件路径关键词列表, 默认为 ["ice-generated"]

        Returns:
            list[str]: 文件列表
        """
        logger.info(f"开始扩展 OSS 文件夹路径: {key}, 是否递归展开: {recursive}")
        if not key.endswith("/"):
            logger.info(f"提供的路径 {key} 不是文件夹路径, 无需扩展")
            return [key]
        expanded_keys = []
        logger.debug(f"检测到 {key} 是文件夹路径, 开始列出文件")
        paginator = self.client.list_objects_v2_paginator()
        for page in paginator.iter_page(
            oss.ListObjectsV2Request(bucket=self.bucket, prefix=key)
        ):
            for obj in page.contents:
                if any(except_word in obj.key for except_word in except_words):
                    logger.debug(f"跳过包含关键词的文件: {obj.key}")
                    continue

                if recursive:
                    expanded_keys.append(obj.key)
                else:
                    if obj.key.startswith(key) and obj.key.count("/") == key.count("/"):
                        expanded_keys.append(obj.key)
        logger.info(f"已扩展 OSS 文件夹路径, 共 {len(expanded_keys)} 个文件")
        return expanded_keys
