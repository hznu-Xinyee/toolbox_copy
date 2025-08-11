import logging
import os
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from pydantic import BaseModel, Field
from toolbox.tools.common import update_task
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)


class GenerateVideoRequest(BaseModel):
    task_id: str = Field(..., description="MV生成任务ID")
    scene_requirements: str = Field(
        "", description="场景要求，将添加到每个视频生成的prompt后面"
    )
    video_prompts: list[str] = Field(..., description="视频场景提示词列表")


class GenerateVideoResult(BaseModel):
    kieai_result: dict = Field(..., description="KieAI原始响应")
    video_urls: list = Field(..., description="视频下载链接列表")
    oss_video_keys: list = Field(..., description="OSS上视频文件路径列表")


def kieai_veo_generate(api_key: str, prompt: str):
    """
    调用 KieAI VEO3 生成视频
    """
    url = "https://api.kie.ai/api/v1/veo/generate"
    payload = {
        "prompt": prompt,
        "model": "veo3_fast",
        "watermark": "",
        "callBackUrl": "playground",
        "aspectRatio": "9:16",
        "seeds": 12345,
        "enableFallback": False,
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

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

    try:
        response = session.post(
            url,
            json=payload,
            headers=headers,
            timeout=(10, 30),
            proxies={"http": None, "https": None},
        )
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"HTTP {response.status_code}", "detail": response.text}
    except requests.exceptions.RequestException as e:
        return {"error": "request_exception", "detail": str(e)}
    except Exception as e:
        return {"error": "unknown_exception", "detail": str(e)}


def kieai_veo_check_status(api_key: str, task_id: str):
    """
    查询 KieAI VEO3 任务状态
    """
    url = f"https://api.kie.ai/api/v1/veo/record-info?taskId={task_id}"
    headers = {"Authorization": f"Bearer {api_key}"}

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

    try:
        response = session.get(
            url,
            headers=headers,
            timeout=(10, 30),
            proxies={"http": None, "https": None},
        )
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"HTTP {response.status_code}", "detail": response.text}
    except requests.exceptions.RequestException as e:
        return {"error": "request_exception", "detail": str(e)}
    except Exception as e:
        return {"error": "unknown_exception", "detail": str(e)}


def generate_video(args: GenerateVideoRequest):
    """
    根据MV脚本生成视频
    Args:
        args (GenerateVideoRequest): 请求体
    """
    update_task(
        task_id=args.task_id,
        tool="generate_video",
        status="processing",
        message="视频生成任务正在处理",
        request_body=args,
    )
    local_files = []
    try:
        # 1. 直接使用请求体中的数据
        video_prompts = args.video_prompts

        if not video_prompts:
            raise ValueError("视频场景提示词列表不能为空")

        logger.info(f"接收到 {len(video_prompts)} 个视频场景")

        # 3. 分批处理video_prompt，每次处理2个
        api_key = "55142967010c0da570c136badeddcae7"  # 临时硬编码
        logger.info(f"KIEAI_API_KEY used: {api_key}")

        all_video_urls = []
        all_oss_video_keys = []
        batch_size = 2

        for batch_start in range(0, len(video_prompts), batch_size):
            batch_end = min(batch_start + batch_size, len(video_prompts))
            batch_prompts = video_prompts[batch_start:batch_end]
            batch_index = batch_start // batch_size

            logger.info(
                f"处理第{batch_index + 1}批视频，包含 {len(batch_prompts)} 个场景: {batch_prompts}"
            )

            # 拼接当前批次的video_prompt
            combined_prompt = " ".join(batch_prompts)

            # 如果有场景要求，添加到prompt后面
            if args.scene_requirements:
                combined_prompt = f"{combined_prompt} {args.scene_requirements}"
                logger.info(
                    f"第{batch_index + 1}批添加场景要求后的prompt: {combined_prompt}"
                )
            else:
                logger.info(f"第{batch_index + 1}批拼接后的prompt: {combined_prompt}")

            # 调用KieAI VEO3生成视频
            result = kieai_veo_generate(api_key=api_key, prompt=combined_prompt)
            logger.info(
                f"任务 {args.task_id} 第{batch_index + 1}批视频生成请求已提交, KieAI返回: {result}"
            )

            # 轮询查询任务状态
            task_id_kieai = result.get("data", {}).get("taskId") or result.get("taskId")
            if not task_id_kieai:
                raise RuntimeError(
                    f"第{batch_index + 1}批KieAI返回中未包含taskId，无法查询任务状态"
                )

            poll_count = 0
            max_polls = 60  # VEO3可能需要更长时间
            poll_interval = 30  # 30秒轮询一次
            video_urls = []

            while poll_count < max_polls:
                poll_count += 1
                info = kieai_veo_check_status(api_key=api_key, task_id=task_id_kieai)
                logger.info(
                    f"第{batch_index + 1}批KieAI VEO3任务状态轮询第{poll_count}次: {info}"
                )

                # 检查KieAI任务状态
                success_flag = info.get("data", {}).get("successFlag")
                if success_flag == 1:  # 成功
                    result_urls = (
                        info.get("data", {}).get("response", {}).get("resultUrls")
                    )
                    if result_urls:
                        video_urls = result_urls  # 直接使用，不需要json.loads
                        break
                    else:
                        raise RuntimeError(
                            f"第{batch_index + 1}批KieAI返回成功但未找到视频URL"
                        )
                elif success_flag == 0:  # 失败或生成中
                    # 检查是否有错误信息
                    error_message = info.get("data", {}).get("errorMessage")
                    if error_message:
                        raise RuntimeError(
                            f"第{batch_index + 1}批KieAI视频生成失败: {error_message}"
                        )
                    else:
                        # 生成中，继续等待
                        time.sleep(poll_interval)
                else:
                    logger.warning(
                        f"第{batch_index + 1}批未知状态: successFlag={success_flag}"
                    )
                    time.sleep(poll_interval)

            if not video_urls:
                raise RuntimeError(
                    f"第{batch_index + 1}批KieAI任务未能在规定时间内完成或未返回视频信息"
                )

            # 下载视频并上传到OSS
            for i, video_url in enumerate(video_urls):
                video_local = f"{args.task_id}_video_{batch_index}_{i}.mp4"
                local_files.append(video_local)

                # 下载视频
                download_success = False
                for download_attempt in range(3):
                    try:
                        logger.info(
                            f"开始下载第{batch_index + 1}批视频{i + 1}，第{download_attempt + 1}次尝试: {video_url}"
                        )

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
                            video_url,
                            stream=True,
                            timeout=(60, 120),
                            proxies={"http": None, "https": None},
                        ) as r:
                            r.raise_for_status()
                            with open(video_local, "wb") as f:
                                for chunk in r.iter_content(chunk_size=8192):
                                    f.write(chunk)
                        download_success = True
                        logger.info(
                            f"第{batch_index + 1}批视频{i + 1}下载成功: {video_local}"
                        )
                        break
                    except Exception as e:
                        logger.warning(
                            f"第{batch_index + 1}批视频{i + 1}下载第{download_attempt + 1}次失败: {e}"
                        )
                        if download_attempt < 2:
                            time.sleep(5)
                        else:
                            raise RuntimeError(
                                f"第{batch_index + 1}批视频{i + 1}下载失败，已重试3次: {e}"
                            )

                if not download_success:
                    raise RuntimeError(f"第{batch_index + 1}批视频{i + 1}下载失败")

                # 上传到OSS
                oss_video_key = f"toolbox/RAP_MV/{args.task_id}/{args.task_id}_video_{batch_index}_{i}.mp4"
                utils.aliyun_oss_utils.upload(
                    local_path=video_local, key=oss_video_key, acl="public-read"
                )
                all_video_urls.extend(video_urls)
                all_oss_video_keys.append(oss_video_key)

                logger.info(
                    f"第{batch_index + 1}批视频处理完成，已上传到OSS: {oss_video_key}"
                )

            # 当前批次处理完成，继续下一批
            logger.info(f"第{batch_index + 1}批视频生成及上传完成，继续处理下一批...")

        logger.info(f"任务 {args.task_id} 视频生成及资源上传成功")
        result_data = GenerateVideoResult(
            kieai_result=result,
            video_urls=all_video_urls,
            oss_video_keys=all_oss_video_keys,
        )
        update_task(
            task_id=args.task_id,
            tool="generate_video",
            status="success",
            message="视频生成及资源上传成功",
            request_body=args,
            result_body=result_data,
        )
        return {
            "kieai_result": result,
            "video_urls": all_video_urls,
            "oss_video_keys": all_oss_video_keys,
        }
    except Exception as e:
        logger.exception(f"任务 {args.task_id} 视频生成失败: {e}")
        update_task(
            task_id=args.task_id,
            tool="generate_video",
            status="failed",
            message=f"视频生成失败: {e}",
            request_body=args,
            result_body=None,
        )
        return {"error": "video_generation_failed", "detail": str(e)}
    finally:
        # 清理本地文件
        for file_path in local_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                logger.warning(f"清理文件失败 {file_path}: {e}")
