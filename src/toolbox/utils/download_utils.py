"""下载常用操作"""

import logging
import time

from requests import Session
from requests.adapters import HTTPAdapter

from toolbox.config.download_config import DownloadConfig

logger = logging.getLogger(__name__)


class DownloadUtils:
    """下载常用操作"""

    def __init__(self, download_config: DownloadConfig) -> None:
        """init

        Args:
            download_config (DownloadConfig): 下载配置
        """
        proxies = {
            "http": download_config.http_proxy,
            "https": download_config.https_proxy,
        }
        adapter = HTTPAdapter(max_retries=download_config.max_retries)
        self.session = Session()
        self.session.proxies.update(proxies)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def download(
        self, url: str, file_name: str | None = None, file_basename: str | None = None
    ) -> str | None:
        """下载文件

        Args:
            url (str): 文件 URL
            file_name (str | None, optional): 带后缀文件名. Defaults to None.
            file_basename (str | None, optional): 不带后缀文件名,
                若设置则自动猜测文件后缀. Defaults to None.

        Returns:
            str | None: 若成功下载则返回文件路径, 否则返回 None.
        """
        try:
            logger.info("开始下载文件: %s", url)
            start_time = time.time()
            response = self.session.get(url, stream=True)
            response.raise_for_status()

            if file_name is None and file_basename is not None:
                extension = response.headers.get("Content-Type", "").split("/")[-1]
                file_name = (
                    f"{file_basename}.{extension}" if extension else f"{file_basename}"
                )

            if file_name is None:
                logger.error("必须提供带后缀文件名或者不带后缀文件名")
                raise ValueError("file_name or file_basename must be provided")

            file_size = int(response.headers.get("Content-Length", 0)) / 1024 / 1024
            with open(file_name, "wb") as file:
                for chunk in response.iter_content(chunk_size=8192):
                    file.write(chunk)
            elapsed_time = time.time() - start_time
            mpbs = file_size / elapsed_time

            logger.info(
                "文件下载成功: %s, 文件大小: %.3f MB, 用时: %.2f s, 下载速度: %.2f MB/s",
                file_name,
                file_size,
                elapsed_time,
                mpbs,
            )
            return file_name
        except Exception as e:
            logger.error("下载文件失败: %s, 错误: %s", url, e)
            return None
