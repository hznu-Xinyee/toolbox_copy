"""视频脚本提取"""

import logging
import os

from pydantic import BaseModel, Field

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
        extra_info (str): 用户补充信息, 供AI参考
        model (str): 使用的模型, 默认 gemini-2.5-flash
    """

    video_url: str
    extra_info: str | None = None


class CoreLayer(BaseModel):
    summary: str = Field(..., description="视频总结")
    hook: str | None = Field(
        default=None, description="视频的原始钩子，视频最开头提供，可能没有"
    )
    hot_topic: str = Field(..., description="视频涉及的热点话题")
    audience: list[str] = Field(..., description="目标受众列表")
    video_audience: str | None = Field(
        default=None,
        description="视频受众综合分析，包含年龄层次、消费能力、兴趣爱好、观看习惯、地域分布等维度",
    )
    brand: str = Field(..., description="品牌信息")
    copywriting: str = Field(..., description="文案要点")


class ShotInfo(BaseModel):
    id: str = Field(..., description="镜头编号")
    frame: str | None = Field(default=None, description="时间帧")
    visual: str | None = Field(default=None, description="视觉内容")
    sound: str | None = Field(default=None, description="声音内容")
    watermark_text: str | None = Field(default=None, description="水印文字")
    subtitle_text: str | None = Field(default=None, description="旁白字幕")
    other_text: str | None = Field(default=None, description="其他文字信息")


class ShotGroup(BaseModel):
    id: str = Field(..., description="分镜编号")
    scene_script: str | None = Field(default=None, description="分镜脚本")
    visual_content: str | None = Field(default=None, description="画面内容")
    audio_content: str | None = Field(default=None, description="音频内容")
    shot_method: str | None = Field(default=None, description="拍摄方法")
    operation_scheme: str | None = Field(default=None, description="运镜方案")
    shooting_angle: str | None = Field(default=None, description="拍摄角度")
    sound_effects: str | None = Field(default=None, description="音效")
    shot_info: list[ShotInfo] = Field(..., description="镜头信息列表")
    watermark_text: str | None = Field(default=None, description="分镜水印文字")
    subtitle_text: str | None = Field(default=None, description="分镜旁白字幕")
    other_text: str | None = Field(default=None, description="分镜其他文字信息")


class NarrativeNode(BaseModel):
    id: str = Field(..., description="叙事节点编号")
    desc: str | None = Field(default=None, description="节点描述")
    core_attraction: str | None = Field(default=None, description="核心吸引点")
    hook_design: str | None = Field(default=None, description="钩子设计")
    pain_point: str | None = Field(default=None, description="痛点")
    value_preview: str | None = Field(default=None, description="价值预告")
    shot_group: list[ShotGroup] = Field(..., description="分镜组列表")


class FourPartOpening(BaseModel):
    content_desc: str | None = Field(default=None, description="开头内容描述")
    core_attraction: str | None = Field(default=None, description="核心吸引点")
    hook_design: str | None = Field(default=None, description="钩子设计")
    attraction_score: float | None = Field(default=None, description="吸引力评分")


class FourPartContinue(BaseModel):
    content_desc: str | None = Field(default=None, description="承接内容描述")
    pain_point: str | None = Field(default=None, description="痛点")
    value_preview: str | None = Field(default=None, description="价值预告")
    continue_score: float | None = Field(default=None, description="承接评分")


class FourPartCore(BaseModel):
    content_desc: str | None = Field(default=None, description="核心内容描述")
    value_delivery: str | None = Field(default=None, description="价值传递")
    brand_placement: str | None = Field(default=None, description="品牌植入")
    value_score: float | None = Field(default=None, description="价值评分")


class FourPartSummary(BaseModel):
    content_desc: str | None = Field(default=None, description="结尾内容描述")
    key_points: str | None = Field(default=None, description="关键点")
    cta_design: str | None = Field(default=None, description="CTA设计")
    marketing_loop: str | None = Field(default=None, description="营销闭环")


class FourPartContentAnalysis(BaseModel):
    opening: FourPartOpening | None = Field(default=None, description="开头分析")
    continue_watch: FourPartContinue | None = Field(
        default=None, description="承接分析"
    )
    core: FourPartCore | None = Field(default=None, description="核心分析")
    summary: FourPartSummary | None = Field(default=None, description="结尾分析")


class VideoStructure(BaseModel):
    core_layer: CoreLayer = Field(..., description="核心层信息")
    narrative_layer: list[NarrativeNode] = Field(
        ..., description="叙事层信息，分层编号结构"
    )
    four_part_content: FourPartContentAnalysis | None = Field(
        default=None, description="四段式内容分析"
    )


CHINESE_PROMPT = """
请根据下方视频内容，输出结构化 JSON，严格遵循以下要求：

1. 只输出标准 JSON，不要输出任何注释、解释、markdown 标记或多余内容。
2. JSON 须包含 core_layer、narrative_layer（分层编号结构）、four_part_content（四段式结构）三个顶层字段。
3. narrative_layer 为数组格式，每个元素包含 id 字段表示分层编号（如 "1"、"2"...，每层下有 "11"、"12"...，每组下有 "111"、"112"...），编号和层级结构必须与示例完全一致。
4. shot_group 为数组格式，每个元素包含 id 字段表示分镜编号。
5. shot_info 为数组格式，每个元素包含 id 字段表示镜头编号。
6. 所有字段名、层级、编号、结构必须与下方示例完全一致，不得增删字段，不得自创结构。
7. 如遇无内容字段请填空字符串 ""，不得省略字段。
8. 字段含义见接口注释。
9. 输出内容必须为标准 JSON 格式。
"""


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
        if not video_path or not os.path.exists(video_path):
            raise RuntimeError(f"视频下载失败: {args.video_url}")
        video_ext = os.path.splitext(video_path)[-1].lower()
        oss_key = f"toolbox/extract_video_script/{task_id}/input{video_ext}"
        utils.aliyun_oss_utils.upload(video_path, key=oss_key)

        text_prompt = CHINESE_PROMPT
        messages = [
            Message(
                role="user",
                contents=[
                    Content(type="video", content=video_path),
                    Content(type="text", content=text_prompt),
                ],
            )
        ]
        response = utils.mllm_utils.get_response(
            model=MLLM_MODEL,
            messages=messages,
            response_format=VideoStructure,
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
            tool="extract_video_script",
            code=200,
            message="视频脚本提取成功",
            request_body=args,
            utils=utils,
        )
    except Exception as e:
        logger.exception(f"任务 {task_id} 运行失败: {e}")
        return toolbox_update(
            tool="extract_video_script",
            code=500,
            message=f"运行失败: {e}",
            request_body=args,
            utils=utils,
        )
