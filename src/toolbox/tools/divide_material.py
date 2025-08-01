"""素材切分"""

import json
import logging
import os
import re
import subprocess
import uuid

from pydantic import BaseModel, Field

from toolbox.tools.common import (
    ToolboxFCRequest,
    update_task,
)
from toolbox.utils.mllm_impl.common import Content, Message
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)

MLLM_MODEL = "gemini-2.5-flash"

# 第二次高精度切割时, 判断有效分镜的最小持续时长 (秒)
MIN_SEGMENT_DURATION_HIGH_PRECISION = 1.5
# 对每个最终切割好的素材末尾额外删除的秒数
END_TRIM_DURATION_BEFORE_UPLOAD = 0.5


class DivideMaterialRequest(BaseModel):
    """素材提取请求体模型"""

    video_url: str
    extra_info: str | None = None
    min_duration: int = Field(default=5, description="最短片段时长 (秒) ")
    max_duration: int = Field(default=30, description="最长片段时长 (秒) ")


class DivideMaterialFCRequest(ToolboxFCRequest, DivideMaterialRequest):
    pass


class MLLMDivideMaterialClipResponse(BaseModel):
    """素材片段模型. 定义了每个视频剪辑的详细元数据, 包括时间、内容描述、场景类别等."""

    start_time: float = Field(
        ..., description="片段起始时间 (秒) , 用于自动切割视频片段, 格式为浮点数. "
    )
    end_time: float = Field(
        ..., description="片段结束时间 (秒) , 用于自动切割视频片段, 格式为浮点数. "
    )
    text_content: str = Field(
        ..., description="文本内容, 画面中出现的文字、标语、字幕、标牌等关键信息. "
    )
    key_frame_description: str = Field(
        ...,
        description="关键帧描述, 对片段核心画面或动作的简要总结, 便于快速理解内容. ",
    )
    object_interaction: str = Field(
        ...,
        description="物体交互, 描述画面中人物与物体、人与人、物体与物体之间的互动行为. ",
    )
    scene_category: str = Field(
        ...,
        description="场景类别, 建议格式为“大类-小类”, 如“室内-厨房”“室外-公园”“办公-会议室”. 可选值包括室内-厨房、室内-卧室、室外-公园、办公-会议室、商业-商场、交通-地铁站等. ",
    )
    usage_suggestion: str = Field(
        ..., description="AI推荐的适用场景, 智能分析该片段适合用于哪些视频类型或场景. "
    )
    visual_style: str = Field(
        ...,
        description="视频的艺术或风格特征, 如动画、实景拍摄、复古风格等. 用于美学分类和风格统一. ",
    )
    narrative_arc: str = Field(
        ...,
        description="叙事结构, 视频中故事或信息的结构, 如起承转合、线性叙述等. 便于理解内容流程和编辑. ",
    )


class MLLMDivideMaterialResponse(BaseModel):
    """素材提取响应体模型. 包含提取出的所有素材片段列表."""

    clips: list[MLLMDivideMaterialClipResponse] = Field(..., description="素材片段列表")


class DivideMaterialClipResult(MLLMDivideMaterialClipResponse):
    """分割素材片段结果模型."""

    oss_path: str = Field(
        ...,
        description="分割后的视频片段在OSS上的存储路径, 便于后续访问和使用. ",
    )


class DivideMaterialResult(BaseModel):
    """素材分割结果模型. 包含分割后的视频片段信息和相关元数据."""

    clips: list[DivideMaterialClipResult] = Field(
        ..., description="分割后的视频片段列表"
    )


PROMPT = """
请根据下方视频内容和提供的物理分镜时间点, 输出结构化 JSON, 严格遵循以下要求：
1. 只输出如下格式的标准 JSON, 不要输出任何注释、解释、markdown 标记、代码块或多余内容. 
2. JSON 须包含 clips 字段, 为片段数组, clips 内每个片段字段必须齐全, 不得增删字段, 不得自创结构. 
3. 如果没有可用片段, clips 字段输出空数组 (clips: []) . 
4. 每个片段的 start_time 和 end_time 必须严格从以下物理分镜时间点中选择：{scene_boundaries}, 但允许合并相邻的分镜片段以满足时长要求(每个片段需要大于等于5s) . 
5. 每个片段的时长 (end_time - start_time) 必须在 {min_duration}-{max_duration} 秒之间, 严格遵守, 不得超出范围. 
6. 如遇无内容字段请填空字符串 "", 不得省略字段. 
7. 所有字段内容必须用简体中文输出, 不得出现英文或其他语言. 如原始内容为英文或其他语言, 保持原样输出. 
"""


def get_video_duration(video_path: str) -> float:
    """使用 ffprobe 获取视频的总时长.

    Args:
        video_path (str): 视频文件路径.

    Returns:
        float: 视频时长 (秒)
    """
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        video_path,
    ]
    result = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True
    )
    output = result.stdout.decode()
    info = json.loads(output)
    return float(info["format"]["duration"])


def detect_scenes(video_path: str, threshold: float = 0.1) -> list[dict]:
    """使用 ffmpeg 检测视频中的场景切换点, 返回分镜时间点列表.

    Args:
        video_path (str): 视频文件路径.
        threshold (float): 场景检测的灵敏度阈值, 值越小越敏感.

    Returns:
        list[dict]: 包含每个分镜的 start_time 和 end_time.
    """
    cmd = [
        "ffmpeg",
        "-i",
        video_path,
        "-filter:v",
        f"select='gt(scene,{threshold})',showinfo",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, text=True
    )
    output = result.stderr
    scenes = []
    last_time = 0.0
    for line in output.splitlines():
        if "showinfo" in line and "pts_time" in line:
            match = re.search(r"pts_time:([0-9.]+)", line)
            if match:
                current_time = float(match.group(1))
                if current_time > last_time:
                    if last_time == 0:
                        scenes.append(
                            {"start_time": last_time, "end_time": current_time}
                        )
                    else:
                        if scenes and scenes[-1]["end_time"] == last_time:
                            scenes[-1]["end_time"] = last_time
                        scenes.append(
                            {"start_time": last_time, "end_time": current_time}
                        )
                    last_time = current_time

    duration = get_video_duration(video_path)
    if last_time < duration:
        if scenes and scenes[-1]["end_time"] != duration:
            scenes.append({"start_time": last_time, "end_time": duration})
        elif not scenes:
            scenes.append({"start_time": 0.0, "end_time": duration})

    for i in range(len(scenes) - 1):
        scenes[i]["end_time"] = scenes[i + 1]["start_time"]

    return scenes


def fine_grained_divide(
    original_video: str,
    clips: list[MLLMDivideMaterialClipResponse],
) -> tuple[list[str], list[MLLMDivideMaterialClipResponse]]:
    """根据Gemini生成的片段信息, 对原始视频进行两阶段切割和精修.
    第一阶段: 根据Gemini提供的原始信息切割临时片段.
    第二阶段: 对临时片段进行高精度分镜检测, 并根据检测结果和最小时长要求精修裁剪范围, 确保片段质量并额外删除末尾部分.

    Args:
        original_video (str): 原始视频文件路径.
        clips (list): Gemini返回的原始片段信息列表.

    Returns:
        tuple[list[str], list[MLLMDivideMaterialClipResponse]]: 包含最终切割出的视频文件路径列表和对应的精修后的片段数据列表.
    """
    output_files = []
    final_clips_data = []  # 存储最终有效的片段数据

    fine_grained_scenes = detect_scenes(original_video, threshold=0.1)

    for idx, clip in enumerate(clips):
        logger.info(
            f"处理片段 {idx + 1}/{len(clips)}, 时长 {clip.start_time}s - {clip.end_time}s"
        )
        original_clip_start = clip.start_time
        original_clip_end = clip.end_time
        actual_start_time = original_clip_start
        actual_end_time = original_clip_start

        sub_scenes = [
            {
                "start_time": scene["start_time"],
                "end_time": scene["end_time"],
            }
            for scene in fine_grained_scenes
            if original_clip_start <= scene["start_time"] <= original_clip_end
            or original_clip_start <= scene["end_time"] <= original_clip_end
        ]
        if not sub_scenes:
            logger.warning("未检测到高精度分镜, 可能是视频内容过于简单或分辨率过低. ")
        sub_scenes[0]["start_time"] = original_clip_start
        sub_scenes[-1]["end_time"] = original_clip_end

        logger.info(f"高精度分镜检测结果 (阈值0.1): {sub_scenes}")

        if not sub_scenes:
            logger.info("片段未检测到高精度分镜, 不进行末尾裁剪. ")
        else:
            last_valid_scene_idx = -1
            for i in range(len(sub_scenes) - 1, -1, -1):  # 从后向前遍历
                duration = sub_scenes[i]["end_time"] - sub_scenes[i]["start_time"]
                # 检查当前子场景的起始时间, 同时确保这个子场景本身的持续时间满足最小要求
                if duration >= MIN_SEGMENT_DURATION_HIGH_PRECISION:
                    last_valid_scene_idx = i
                    break

            if last_valid_scene_idx == -1:
                logger.warning(
                    f"片段未找到任何大于等于{MIN_SEGMENT_DURATION_HIGH_PRECISION}s 的有效分镜来确定结束点, 该片段无效, 跳过"
                )
                continue

            # 使用找到的最后一个有效分镜的结束时间作为裁剪的结束点
            actual_end_time = sub_scenes[last_valid_scene_idx]["end_time"]
            logger.info(f"片段确定新的结束时间为 {actual_end_time:.2f}s")

        # 额外删除每个素材末尾的 END_TRIM_DURATION_BEFORE_UPLOAD 秒
        if (
            actual_end_time - actual_start_time
            > MIN_SEGMENT_DURATION_HIGH_PRECISION + END_TRIM_DURATION_BEFORE_UPLOAD
        ):
            logger.info(f"准备额外从末尾裁剪 {END_TRIM_DURATION_BEFORE_UPLOAD}s")
            actual_end_time -= END_TRIM_DURATION_BEFORE_UPLOAD

        logger.info(
            f"片段最终裁剪范围：[{actual_start_time:.2f}s - {actual_end_time:.2f}s]"
        )

        # 3. 最终切割并保存
        final_out_name = str(uuid.uuid4()) + ".mp4"
        final_out_path = f"/tmp/{final_out_name}"

        final_cmd = [
            "ffmpeg",
            "-ss",
            str(actual_start_time),
            "-to",
            str(actual_end_time),
            "-i",
            original_video,
            "-c",
            "copy",
            final_out_path,
        ]

        subprocess.run(
            final_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        output_files.append(final_out_path)

        clip.start_time = actual_start_time
        clip.end_time = actual_end_time
        final_clips_data.append(clip)

        logger.info(f"片段 {idx + 1} 切割完成并成功保存到 {final_out_path}")

    return output_files, final_clips_data


def divide_material(args: DivideMaterialFCRequest):
    """主要素材切分函数. 负责下载视频、进行分镜检测、调用MLLM模型分析、切割视频片段、上传至OSS并记录数据.

    Args:
        args (DivideMaterialFCRequest): 包含视频URL和时长限制的请求体.
    """
    task_id = args.task_id
    update_task(
        task_id=task_id,
        tool="divide_material",
        status="processing",
        message="任务正在处理",
        request_body=args,
    )

    try:
        # 1. 下载视频
        video_path = utils.download_utils.download(
            url=args.video_url, file_basename=task_id
        )
        if not video_path or not os.path.exists(video_path):
            raise RuntimeError(f"视频下载失败: {args.video_url}")

        # 2. 第一次物理分镜检测 (为Gemini提供相对粗略的分镜)
        scene_list = detect_scenes(video_path, threshold=0.4)
        logger.info(f"第一次物理分镜检测完成 (阈值0.4) , 分镜数量: {len(scene_list)}")
        logger.info(f"scene_list: {scene_list}")

        # 格式化分镜信息为 JSON 字符串
        scene_boundaries = json.dumps(scene_list, ensure_ascii=False)

        # 3. 构建并调用MLLM模型
        text_prompt = PROMPT.format(
            min_duration=args.min_duration,
            max_duration=args.max_duration,
            scene_boundaries=scene_boundaries,
        )

        messages = [
            Message(
                role="user",
                contents=[
                    Content(type="video", content=video_path),
                    Content(type="text", content=text_prompt),
                ],
            )
        ]

        mllm_response = utils.mllm_utils.get_response(
            model=MLLM_MODEL,
            messages=messages,
            response_format=MLLMDivideMaterialResponse,
        )
        parsed_response = MLLMDivideMaterialResponse.model_validate_json(mllm_response)

        # 5. 切割和精修视频片段
        processed_video_files, processed_clip_info = fine_grained_divide(
            video_path,
            parsed_response.clips,
        )
        result_clips = []

        for idx, (video_file, clip_info) in enumerate(
            zip(processed_video_files, processed_clip_info)
        ):
            filename = video_file.split("/")[-1]
            oss_video_key = f"toolbox/divide_material/{task_id}/video/{filename}"

            utils.aliyun_oss_utils.upload(video_file, key=oss_video_key)

            result_clips.append(
                DivideMaterialClipResult(
                    **clip_info.model_dump(), oss_path=oss_video_key
                )
            )

        result = DivideMaterialResult(clips=result_clips)
        logger.info(f"任务 {task_id} 运行成功, 结果: {result}")
        update_task(
            task_id=task_id,
            tool="divide_material",
            status="success",
            message="素材分割成功",
            request_body=args,
            result_body=result,
        )
    except Exception as e:
        logger.exception(f"任务 {task_id} 运行失败: {e}")
        update_task(
            task_id=task_id,
            tool="divide_material",
            status="failed",
            message=f"运行失败: {e}",
            request_body=args,
            result_body=None,
        )
