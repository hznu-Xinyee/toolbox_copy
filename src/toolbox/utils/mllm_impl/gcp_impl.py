"""GCP 实现"""

import base64
import logging
import mimetypes
import time

from google import genai

from toolbox.config.gcp_config import GCPConfig
from toolbox.utils.mllm_impl.common import Message

logger = logging.getLogger(__name__)


class GCPImpl:
    """GCP 实现"""

    def __init__(self, gcp_config: GCPConfig):
        self.client = genai.Client(
            api_key=gcp_config.api_key,
        )

    def _parse_messages(self, messages: list[Message]) -> list:
        """解析消息为 GCP 格式"""
        parsed_messages = []
        for message in messages:
            role = "user" if message.role in ["user", "system"] else "model"
            parts = []
            for content in message.contents:
                if content.type == "text":
                    parts.append({"text": content.content})
                elif content.type == "image":
                    mime_type = mimetypes.guess_type(content.content)[0]
                    with open(content.content, "rb") as f:
                        data = base64.b64encode(f.read())
                    parts.append(
                        {
                            "inlineData": {
                                "mimeType": mime_type,
                                "data": data,
                            }
                        }
                    )
                elif content.type == "video":
                    logger.info("开始上传视频文件: %s", content.content)
                    video_file = self.client.files.upload(file=content.content)
                    while self.client.files.get(name=video_file.name).state != "ACTIVE":
                        logger.info("等待视频文件上传完成...")
                        time.sleep(3)
                    logger.info("视频文件上传完成: %s", video_file.name)
                    parts.append(
                        {
                            "fileData": {
                                "mimeType": video_file.mime_type,
                                "fileUri": video_file.uri,
                            }
                        }
                    )
                else:
                    raise RuntimeError(f"未知的内容类型: {content.type}")
            parsed_messages.append({"role": role, "parts": parts})
        return parsed_messages

    def get_response(
        self,
        model: str,
        messages: list[Message],
        response_format: object | None = None,
    ) -> str:
        """获取响应内容

        Args:
            model (str): 模型名称
            messages (list[Message]): 消息列表
            response_format (object | None): 响应格式, 默认为 None

        Returns:
            str: 响应内容
        """
        parsed_messages = self._parse_messages(messages)
        response = self.client.models.generate_content(
            model=model,
            contents=parsed_messages,
            config={
                "response_mime_type": "application/json",
                "response_schema": response_format,
            },
        )
        return response.text
