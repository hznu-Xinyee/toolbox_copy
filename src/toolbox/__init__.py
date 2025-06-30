"""log config"""

import datetime
import logging.config
import os

import pytz
import requests

os.makedirs("log", exist_ok=True)

LOG_TIMESTAMP = datetime.datetime.now(pytz.timezone("Asia/Shanghai")).strftime(
    "%Y-%m-%d_%H-%M-%S"
)
LOGGING_CONFIG = {
    "version": 1,
    "formatters": {
        "default": {
            "format": "%(asctime)s, [ %(levelname)s ] ( %(filename)s:%(lineno)s ) %(message)s"
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
            "level": "INFO",
        },
        "file": {
            "class": "logging.FileHandler",
            "filename": f"log/{LOG_TIMESTAMP}.log",
            "formatter": "default",
            "level": "INFO",
        },
    },
    "root": {"level": "INFO", "handlers": ["console", "file"]},
}
logging.config.dictConfig(LOGGING_CONFIG)

logger = logging.getLogger(__name__)
logger.info("容器已启动, 日志配置已加载")

try:
    from dotenv import load_dotenv

    if load_dotenv():
        logger.info("已从 .env 文件加载环境变量")

        config_url = os.getenv("CONFIG_URL")
        if config_url is not None:
            logger.info(f"已加载环境变量 CONFIG_URL: {config_url}")

        token = os.getenv("TOKEN")
        if token is not None:
            logger.info(f"已加载环境变量 TOKEN: {token[:10]}...")
    else:
        logger.warning("未找到 .env 文件")
except ImportError:
    logger.warning("python-dotenv 未安装，跳过 .env 文件加载")


if os.path.exists("config.json"):
    logger.info("本地已存在 config.json 配置文件, 跳过下载")
else:
    logger.info("本地不存在 config.json 配置文件, 尝试在线下载")
    try:
        config_url = os.environ.get("CONFIG_URL", None)
        token = os.environ.get("TOKEN", None)
        if not config_url or not token:
            raise ValueError("CONFIG_URL 或 TOKEN 环境变量未设置")
        headers = {
            "Authorization": f"Bearer {token}",
        }
        with open("config.json", "w") as f:
            f.write(requests.get(config_url, headers=headers).text)
        logger.info("成功在线下载 config.json")
    except Exception as e:
        logger.error(f"在线下载 config.json 失败: {e}")
