"""视频脚本提取"""

import json
import logging
import os

from jinja2 import Template
from pydantic import BaseModel, Field
from scenedetect import (
    AdaptiveDetector,
    detect,
    open_video,
)

from toolbox.tools.common import (
    ToolboxRequestBody,
    ToolboxResponseBody,
    toolbox_init,
    toolbox_update,
)
from toolbox.utils.mllm_impl.common import Content, Message

logger = logging.getLogger(__name__)


MLLM_MODEL = "gemini-2.5-flash"


class ExtractVideoScriptRequestBody(ToolboxRequestBody):
    """
    视频脚本提取请求体

    Attributes:
        video_url (str): 视频链接
        language (str): 语言, 默认 chinese, 可选值:
            - chinese
            - english
        extra_info (str): 用户补充信息, 供AI参考
        min_duration (float): 最小场景持续时间（秒）, 默认 3 秒
        model (str): 使用的模型, 默认 gemini-2.5-flash
    """

    video_url: str
    language: str = "chinese"
    extra_info: str | None = None
    min_scene_duration: float = 3


class MLLMExtractedSceneResult(BaseModel):
    """MLLM 分镜提取结果"""

    start_time: float = Field(
        description="分镜开始时间（秒）",
    )
    end_time: float = Field(
        description="分镜结束时间（秒）",
    )
    summary: str = Field(
        description="分镜大致内容, 例如: '产品展示'、'用户使用场景'、'产品功能介绍'",
    )
    visual_content: str = Field(
        description="画面内容, 只描述画面性的内容, 不需要描述字幕. 例如: '展示了一个人做深蹲的动作'",
    )
    audio_content: str = Field(
        description="旁白内容, 这个分镜内旁白的内容. 保持完整输出, 不要省略内容.",
    )
    shot_method: str = Field(
        description="镜头拍摄方法, 例如: '特写镜头'、'全景镜头'、'慢动作镜头'",
    )


class MLLMExtractedHookResult(BaseModel):
    """MLLM 分镜钩子提取结果"""

    content: str = Field(
        description="此视频的钩子内容, 视频中吸引观众注意的关键内容内容, 直接摘录自视频中最具钩子作用的一句话或片段 (台词). 例如: '你知道吗？每天只需10分钟，你就能拥有完美身材！'",
    )
    principle: str = Field(
        description="此视频的钩子的原理, 分析这个视频的钩子是怎么留住目标人群的, 例如: '通过展示快速见效的健身方法吸引观众关注'",
    )
    advantage: str = Field(
        description="此视频的钩子的优点, 分析这个视频的钩子的表述有什么优点, 例如: '短时间内传达了健身的高效性和可行性'",
    )


class MLLMExtractedVideoResult(BaseModel):
    """MLLM 提取视频结果"""

    summary: str = Field(
        description="视频内容总结, 例如: '这是一个关于健身的短视频，展示了如何进行高效的全身锻炼。'",
    )
    audience: list[str] = Field(
        description="目标受众标签列表, 例如: ['年轻人', '科技爱好者', '健身爱好者']",
    )
    copywriting: str = Field(
        description="视频文案, 也就是视频旁白的叙述内容",
    )
    hook: MLLMExtractedHookResult = Field(
        description="视频钩子，视频中吸引观众注意的关键内容内容",
    )
    scenes: list[MLLMExtractedSceneResult] = Field(
        description="分镜列表, 每个分镜包含场景、画面内容、旁白内容和镜头拍摄方法",
    )
    materials: list[str] = Field(
        description="视频画面素材, 如果我们拍这种视频需要去视频平台搜什么关键词, 例如: ['健身房 运动', '运动器材 使用']",
    )


ENGLISH_PROMPT = """This is a marketing video. I have already completed the video scene detection in advance, as shown below:
```json
{{ scene_list }}
```
{% if extra_info %}
In addition, I also gave you some additional information for reference:
{{ extra_info }}
{% endif %}
You need to analyze this advertising video and output the corresponding JSON structure according to the structured requirements I gave you.
Remember, OUTPUT IN ENGLISH."""

CHINESE_PROMPT = """这是一段营销广告视频, 我已经提前将视频分镜检测完成, 如下给出:
```json
{{ scene_list }}
```
{% if extra_info %}
除此以外, 我还给了你一些额外信息供参考:
{{ extra_info }}
{% endif %}
你需要对这个广告视频进行分析, 并依据我给你的结构化要求输出对应的 JSON 结构.
请注意, 用中文输出."""


def extract_video_script(args: ExtractVideoScriptRequestBody) -> ToolboxResponseBody:
    """视频脚本提取

    Args:
        args (ExtractVideoScriptRequestBody): 请求体

    Returns:
        ToolboxResponseBody: 工具箱响应体
    """
    init_result = toolbox_init(args)
    if isinstance(init_result, ToolboxResponseBody):
        return init_result
    task_id, utils = init_result

    toolbox_update(
        task_id=task_id,
        tool="extract_video_script",
        code=202,
        message="任务正在处理",
        request_body=args,
        utils=utils,
    )

    try:
        video_path = utils.download_utils.download(
            url=args.video_url, file_basename=task_id
        )
        video_ext = os.path.splitext(video_path)[-1].lower()
        if not video_path or not os.path.exists(video_path):
            raise RuntimeError(f"视频下载失败: {args.video_url}")
        oss_key = f"toolbox/extract_video_script/{task_id}/input{video_ext}"
        utils.aliyun_oss_utils.upload(video_path, key=oss_key)

        video_frame_rate = open_video(video_path).frame_rate
        min_scene_len = video_frame_rate * args.min_scene_duration
        detected_scene_list = detect(
            video_path,
            AdaptiveDetector(min_scene_len=min_scene_len),
            start_in_scene=True,
        )
        scene_list = []
        for index, scene_item in enumerate(detected_scene_list):
            start_time = scene_item[0].get_seconds()
            end_time = scene_item[1].get_seconds()
            logger.info(f"检测到分镜: {start_time:.2f}s - {end_time:.2f}s")
            scene_list.append(
                {"index": index, "start_time": start_time, "end_time": end_time}
            )

        text_prompt = Template(
            ENGLISH_PROMPT if args.language == "english" else CHINESE_PROMPT
        ).render(
            {
                "scene_list": json.dumps(scene_list, ensure_ascii=False, indent=4),
                "extra_info": args.extra_info,
            }
        )
        messages = []
        messages.append(
            Message(
                role="user",
                contents=[
                    Content(type="video", content=video_path),
                    Content(type="text", content=text_prompt),
                ],
            )
        )
        response = utils.mllm_utils.get_response(
            model=MLLM_MODEL,
            messages=messages,
            response_format=MLLMExtractedVideoResult,
        )
        if not response:
            raise RuntimeError("MLLM 分析结果为空")

        with open("result.json", "w", encoding="utf-8") as f:
            f.write(response)
        utils.aliyun_oss_utils.upload(
            local_path="result.json",
            key=f"toolbox/extract_video_script/{task_id}/result.json",
        )

        operation = """
INSERT INTO extract_video_script
(task_id, data)
VALUES (%s, %s)
"""
        params = (
            task_id,
            response,
        )
        utils.mysql_utils.execute(operation, params)
        logger.info(f"任务 {task_id} 运行成功, 结果: {response}")

        return toolbox_update(
            task_id=task_id,
            tool="extract_video_script",
            code=200,
            message="视频脚本提取成功",
            request_body=args,
            utils=utils,
        )
    except Exception as e:
        logger.exception(f"任务 {task_id} 运行失败: {e}")
        return toolbox_update(
            task_id=task_id,
            tool="extract_video_script",
            code=500,
            message=f"运行失败: {e}",
            request_body=args,
            utils=utils,
        )
