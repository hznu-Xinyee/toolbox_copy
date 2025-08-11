"""图片生成工具"""

import logging
import os
import requests

from toolbox.utils.utils import utils

# 通过 pip install 'volcengine-python-sdk[ark]' 安装方舟SDK
try:
    from volcenginesdkarkruntime import Ark

    ARK_AVAILABLE = True
except ImportError:
    ARK_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("volcenginesdkarkruntime 未安装，图片生成功能将不可用")

logger = logging.getLogger(__name__)


def process_lyrics_with_images(response_data: dict, task_id: str) -> list[dict]:
    """处理歌词数据，为每个video_prompt生成图片

    Args:
        response_data: MLLM返回的原始数据
        task_id: 任务ID

    Returns:
        处理后的歌词列表，包含图片链接
    """
    if not ARK_AVAILABLE:
        logger.warning("ARK SDK未安装，跳过图片生成")
        return _process_lyrics_without_images(response_data)

    # 检查API密钥
    api_key = os.environ.get("ARK_API_KEY")
    if not api_key:
        logger.warning("ARK_API_KEY环境变量未设置，跳过图片生成")
        return _process_lyrics_without_images(response_data)

    try:
        # 初始化Ark客户端
        client = Ark(
            base_url="https://ark.cn-beijing.volces.com/api/v3",
            api_key=api_key,
        )
    except Exception as e:
        logger.error(f"ARK客户端初始化失败: {e}")
        return _process_lyrics_without_images(response_data)

    processed_lyrics = []

    for i, item in enumerate(response_data.get("lyrics_and_prompts", [])):
        lyric = item.get("lyric", "")
        video_prompt = item.get("video_prompt", "")

        # 生成图片
        image_url = _generate_single_image(client, video_prompt, task_id, i + 1)

        # 构建处理后的歌词项
        processed_item = {
            "lyric": lyric,
            "video_prompt": video_prompt,
            "image_url": image_url,
        }

        processed_lyrics.append(processed_item)

    return processed_lyrics


def _generate_single_image(client, prompt: str, task_id: str, index: int) -> str | None:
    """生成单张图片的内部函数"""
    try:
        # 在提示词中加入风格要求
        full_prompt = f"realistic, cinematic, high-definition photography, real-world texture, {prompt}"

        logger.info(f"开始生成图片 {index}: {full_prompt[:50]}...")

        # 生成图片
        images_response = client.images.generate(
            model="doubao-seedream-3-0-t2i-250415",
            prompt=full_prompt,
        )

        if not images_response.data or not images_response.data[0].url:
            logger.error(f"图片生成失败，响应: {images_response}")
            return None

        image_url = images_response.data[0].url
        logger.info(f"图片生成成功: {image_url}")

        # 下载图片
        img_name = f"{task_id}_image_{index}.jpg"
        img_path = os.path.join("/tmp", img_name)

        response = requests.get(image_url, timeout=30)
        response.raise_for_status()

        with open(img_path, "wb") as f:
            f.write(response.content)

        # 上传到OSS
        oss_img_key = f"toolbox/generate_mv/{task_id}/images/{img_name}"
        utils.aliyun_oss_utils.upload(img_path, key=oss_img_key, acl="public-read")

        # 清理本地文件
        os.remove(img_path)

        logger.info(f"图片已上传到OSS: {oss_img_key}")
        return oss_img_key

    except Exception as e:
        logger.error(f"图片生成或上传失败: {e}")
        return None


def _process_lyrics_without_images(response_data: dict) -> list[dict]:
    """不生成图片时的处理函数"""
    processed_lyrics = []

    for item in response_data.get("lyrics_and_prompts", []):
        processed_item = {
            "lyric": item.get("lyric", ""),
            "video_prompt": item.get("video_prompt", ""),
            "image_url": None,
        }
        processed_lyrics.append(processed_item)

    return processed_lyrics
