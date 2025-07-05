"""MLLM 常用操作"""

from toolbox.config.gcp_config import GCPConfig
from toolbox.utils.mllm_impl.common import Message
from toolbox.utils.mllm_impl.gcp_impl import GCPImpl


class MLLMUtils:
    """MLLM 常用操作"""

    def __init__(self, gcp_config: GCPConfig) -> None:
        self.gcp_impl = GCPImpl(gcp_config=gcp_config)

    def get_response(
        self,
        model: str,
        messages: list[Message],
        response_format: object | None = None,
    ) -> str:
        """获取响应内容

        Args:
            model (str): 模型名称, 可选值包括:
                - "gemini-2.5-flash"
            messages (list[Message]): 消息列表
            response_format (object | None): JSON 响应格式, 默认为 None

        Returns:
            str: 响应内容
        """
        if model in ["gemini-2.5-flash"]:
            return self.gcp_impl.get_response(
                model=f"models/{model}",
                messages=messages,
                response_format=response_format,
            )
        else:
            raise RuntimeError(f"未知的模型: {model}")
