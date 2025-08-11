"""
阿里云百炼OpenAI兼容embedding工具
"""

import os
import json
import logging
from openai import OpenAI
from typing import List, Literal

logger = logging.getLogger(__name__)


class EmbeddingUtils:
    """
    百炼OpenAI兼容embedding工具
    """

    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        # 支持环境变量和参数传入
        self.api_key = api_key or os.getenv("DASHSCOPE_API_KEY")
        self.base_url = base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1"
        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)

    def embed_json_file(
        self,
        json_path: str,
        text_fields: List[str] = ["key_frame_description", "text_content"],
        model: str = "text-embedding-v4",
        dimensions: int = 1024,
        encoding_format: Literal["float", "base64"] = "float",
    ) -> List[float]:
        """
        读取json文件，提取指定字段文本，拼接后生成embedding向量
        Args:
            json_path (str): json文件路径
            text_fields (List[str]): 需要提取的字段名
            model (str): embedding模型
            dimensions (int): 向量维度
            encoding_format (str): 向量格式
        Returns:
            List[float]: embedding向量
        """
        if not os.path.exists(json_path):
            raise FileNotFoundError(f"文件不存在: {json_path}")
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # 拼接所有指定字段内容
        texts = []
        for field in text_fields:
            value = data.get(field, "")
            if value:
                texts.append(str(value))
        if not texts:
            raise ValueError(f"json文件未包含指定字段: {text_fields}")
        input_text = "\n".join(texts)
        logger.info(f"调用embedding，输入文本: {input_text[:50]}...")
        # 调用OpenAI兼容接口
        resp = self.client.embeddings.create(
            model=model,
            input=input_text,
            dimensions=dimensions,
            encoding_format=encoding_format,
        )
        # 兼容返回格式
        if hasattr(resp, "data") and resp.data and hasattr(resp.data[0], "embedding"):
            return resp.data[0].embedding
        else:
            raise RuntimeError(f"embedding接口返回异常: {resp}")

    def embed_json_files_batch(
        self,
        json_paths: list[str],
        text_fields: list[str] = ["key_frame_description", "text_content"],
        model: str = "text-embedding-v4",
        dimensions: int = 1024,
        encoding_format: Literal["float", "base64"] = "float",
        batch_size: int = 10,
    ) -> list[list[float]]:
        """
        批量读取json文件，分批生成embedding向量
        Args:
            json_paths (list[str]): json文件路径列表
            text_fields (list[str]): 需要提取的字段名
            model (str): embedding模型
            dimensions (int): 向量维度
            encoding_format (str): 向量格式
            batch_size (int): 每批最大条数（text-embedding-v4最大10条）
        Returns:
            list[list[float]]: 所有embedding向量
        """

        all_embeddings = []
        total = len(json_paths)
        for i in range(0, total, batch_size):
            batch_files = json_paths[i : i + batch_size]
            batch_texts = []
            for json_path in batch_files:
                if not os.path.exists(json_path):
                    raise FileNotFoundError(f"文件不存在: {json_path}")
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                texts = []
                for field in text_fields:
                    value = data.get(field, "")
                    if value:
                        texts.append(str(value))
                if not texts:
                    raise ValueError(
                        f"json文件未包含指定字段: {text_fields}, 文件: {json_path}"
                    )
                batch_texts.append("\n".join(texts))
            logger.info(
                f"批量embedding: 第{i // batch_size + 1}批, 共{len(batch_texts)}条"
            )
            resp = self.client.embeddings.create(
                model=model,
                input=batch_texts,
                dimensions=dimensions,
                encoding_format=encoding_format,
            )
            # 兼容返回格式
            if hasattr(resp, "data") and resp.data:
                for item in resp.data:
                    if hasattr(item, "embedding"):
                        all_embeddings.append(item.embedding)
                    else:
                        raise RuntimeError(f"embedding接口返回异常: {item}")
            else:
                raise RuntimeError(f"embedding接口返回异常: {resp}")
        return all_embeddings
