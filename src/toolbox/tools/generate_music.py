import json
import logging
import os
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from pydantic import BaseModel, Field
from toolbox.tools.common import update_task
from toolbox.utils.utils import utils
from toolbox.utils.kieai_utils import (
    kieai_create_task,
    kieai_get_task_info,
    kieai_get_timestamped_lyrics,
)

logger = logging.getLogger(__name__)


class GenerateMusicRequest(BaseModel):
    task_id: str = Field(..., description="MV生成任务ID")
    style_prompt: str = Field(..., description="音乐风格")
    title: str = Field(..., description="MV标题")
    lyrics: str = Field(..., description="歌词内容")


class GenerateMusicResult(BaseModel):
    kieai_result: dict = Field(..., description="KieAI原始响应")
    mp3_url: str = Field(..., description="MP3下载链接")
    oss_mp3_key: str = Field(..., description="OSS上MP3文件路径")
    timestamped_lyrics: dict = Field(..., description="时间戳歌词数据")
    oss_lyrics_key: str = Field(..., description="OSS上时间戳歌词文件路径")


def generate_music(args: GenerateMusicRequest):
    """
    根据MV脚本生成音乐，并处理后续资源
    Args:
        args (GenerateMusicRequest): 请求体
    """
    update_task(
        task_id=args.task_id,
        tool="generate_music",
        status="processing",
        message="音乐生成任务正在处理",
        request_body=args,
    )
    mp3_local = f"{args.task_id}.mp3"
    lyrics_json_local = f"{args.task_id}_timestamped_lyrics.json"
    try:
        # 1. 直接使用请求体中的数据
        lyrics = args.lyrics
        title = args.title

        if not lyrics:
            raise ValueError("歌词内容不能为空")
        # 3. 调用Kie AI生成音乐
        api_key = "55142967010c0da570c136badeddcae7"  # 临时硬编码
        logger.info(f"KIEAI_API_KEY used: {api_key}")
        result = kieai_create_task(
            api_key=api_key,
            prompt=lyrics,
            style=args.style_prompt,
            title=title,
            custom_mode=True,
            instrumental=False,
            model="V4_5PLUS",
            callback_url="playground",
        )
        logger.info(f"任务 {args.task_id} 音乐生成请求已提交, KieAI返回: {result}")

        # 4. 轮询查询任务状态
        task_id_kieai = result.get("data", {}).get("taskId") or result.get("taskId")
        if not task_id_kieai:
            raise RuntimeError("KieAI返回中未包含taskId，无法查询任务状态")
        poll_count = 0
        max_polls = 30
        poll_interval = 10  # 秒
        mp3_url = None
        audio_id = None
        while poll_count < max_polls:
            poll_count += 1
            info = kieai_get_task_info(api_key=api_key, task_id=task_id_kieai)
            logger.info(f"KieAI任务状态轮询第{poll_count}次: {info}")
            if info.get("data", {}).get("status") == "SUCCESS":
                # KieAI 返回的是 sunoData 数组，取第一个音频
                suno_data = info.get("data", {}).get("response", {}).get("sunoData", [])
                if suno_data:
                    # 使用 sourceAudioUrl 作为主要下载链接
                    mp3_url = suno_data[0].get("sourceAudioUrl")
                    audio_id = suno_data[0].get("id")
                    break
                else:
                    raise RuntimeError("KieAI返回成功但未找到音频数据")
            elif info.get("data", {}).get("status") == "FAILED":
                raise RuntimeError(f"KieAI音乐生成失败: {info}")
            time.sleep(poll_interval)
        if not mp3_url or not audio_id:
            raise RuntimeError("KieAI任务未能在规定时间内完成或未返回音频信息")

        # 5. 下载MP3（添加重试机制，使用与kieai_utils相同的网络配置）
        download_success = False
        for download_attempt in range(3):  # 最多重试3次
            try:
                logger.info(f"开始下载MP3，第{download_attempt + 1}次尝试: {mp3_url}")

                # 使用与kieai_utils相同的session配置
                session = requests.Session()
                retry_strategy = Retry(
                    total=3,
                    backoff_factor=1,
                    status_forcelist=[429, 500, 502, 503, 504],
                )
                adapter = HTTPAdapter(max_retries=retry_strategy)
                session.mount("http://", adapter)
                session.mount("https://", adapter)
                session.proxies = {"http": None, "https": None}

                with session.get(
                    mp3_url,
                    stream=True,
                    timeout=(30, 60),
                    proxies={"http": None, "https": None},
                ) as r:
                    r.raise_for_status()
                    with open(mp3_local, "wb") as f:
                        for chunk in r.iter_content(chunk_size=8192):
                            f.write(chunk)
                download_success = True
                logger.info(f"MP3下载成功: {mp3_local}")
                break
            except Exception as e:
                logger.warning(f"MP3下载第{download_attempt + 1}次失败: {e}")
                if download_attempt < 2:  # 不是最后一次尝试
                    time.sleep(5)  # 等待5秒后重试
                else:
                    raise RuntimeError(f"MP3下载失败，已重试3次: {e}")

        if not download_success:
            raise RuntimeError("MP3下载失败")
        # 6. 上传MP3到OSS
        oss_mp3_key = f"toolbox/RAP_MV/{args.task_id}/{args.task_id}.mp3"
        utils.aliyun_oss_utils.upload(
            local_path=mp3_local, key=oss_mp3_key, acl="public-read"
        )

        # 7. 获取时间戳歌词
        timestamped_lyrics = kieai_get_timestamped_lyrics(
            api_key=api_key, task_id=task_id_kieai, audio_id=audio_id
        )
        # 8. 上传时间戳歌词到OSS
        with open(lyrics_json_local, "w", encoding="utf-8") as f:
            json.dump(timestamped_lyrics, f, ensure_ascii=False, indent=2)
        oss_lyrics_key = (
            f"toolbox/RAP_MV/{args.task_id}/{args.task_id}_timestamped_lyrics.json"
        )
        utils.aliyun_oss_utils.upload(
            local_path=lyrics_json_local, key=oss_lyrics_key, acl="public-read"
        )

        logger.info(f"任务 {args.task_id} 音乐生成及资源上传成功")
        result_data = GenerateMusicResult(
            kieai_result=result,
            mp3_url=mp3_url,
            oss_mp3_key=oss_mp3_key,
            timestamped_lyrics=timestamped_lyrics,
            oss_lyrics_key=oss_lyrics_key,
        )
        update_task(
            task_id=args.task_id,
            tool="generate_music",
            status="success",
            message="音乐生成及资源上传成功",
            request_body=args,
            result_body=result_data,
        )
        return {
            "kieai_result": result,
            "mp3_url": mp3_url,
            "oss_mp3_key": oss_mp3_key,
            "timestamped_lyrics": timestamped_lyrics,
            "oss_lyrics_key": oss_lyrics_key,
        }
    except Exception as e:
        logger.exception(f"任务 {args.task_id} 音乐生成失败: {e}")
        update_task(
            task_id=args.task_id,
            tool="generate_music",
            status="failed",
            message=f"音乐生成失败: {e}",
            request_body=args,
            result_body=None,
        )
        return {"error": "music_generation_failed", "detail": str(e)}
    finally:
        # 清理本地文件
        for file_path in [mp3_local, lyrics_json_local]:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                logger.warning(f"清理文件失败 {file_path}: {e}")
