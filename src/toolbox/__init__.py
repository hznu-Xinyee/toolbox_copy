"""log config"""

import datetime
import logging.config
import os

import pytz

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
