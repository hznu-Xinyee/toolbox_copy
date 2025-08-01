"""视频脚本提取"""

import json
import logging
import os

from pydantic import BaseModel, Field
from sqlalchemy import insert

from toolbox.models.database.extract_video_script import ExtractVideoScriptTable
from toolbox.tools.common import (
    ToolboxFCRequest,
    update_task,
)
from toolbox.utils.mllm_impl.common import Content, Message
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)


MLLM_MODEL = "gemini-2.5-flash"


class ExtractVideoScriptRequest(BaseModel):
    """视频脚本提取请求体"""

    video_url: str = Field(description="视频链接")
    extra_info: str | None = Field(default=None, description="用户补充信息, 供AI参考")


class ExtractVideoScriptFCRequest(ToolboxFCRequest, ExtractVideoScriptRequest):
    pass


class CoreLayer(BaseModel):
    summary: str = Field(
        ...,
        description="视频总结，需详细描述视频主旨、内容亮点、情感氛围等，不少于2-3句话",
    )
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
    copywriting: str = Field(
        ...,
        description="总结整个视频的文案，文案之间用;分割。只提取广告语、宣传语、产品介绍、核心观点、号召性用语等与内容表达直接相关的文案，不包含与文案无关的字幕、时间、地名、人物名、品牌水印、月份、日期、纯数字、无意义词语等（如April、September、四月、九月等）。不包含水印、旁白字幕、背景说明、无关屏幕文字，只保留真正的文案内容，保持原文顺序，不做任何修改。只输出文案内容，不要输出任何解释、注释、markdown、代码块等。",
    )
    copywriting_chinese: str = Field(
        ...,
        description="总结整个视频的文案，文案之间用;分割。无论原文是什么语言，全部翻译成中文。只提取与内容表达直接相关的文案，不包含与文案无关的字幕、时间、地名、人物名、品牌水印、月份、日期、纯数字、无意义词语等（如April、September、四月、九月等）。不包含水印、旁白字幕、背景说明、无关屏幕文字，只保留真正的文案内容，保持原文顺序。只输出翻译后的文案内容，不要输出任何解释、注释、markdown、代码块等。",
    )
    copywriting_key: str = Field(
        ...,
        description="文案要点（分点总结，每点简明扼要，概括文案核心内容）。只基于真正的文案内容进行总结，不包含无关信息。",
    )


class ShotInfo(BaseModel):
    id: str = Field(..., description="镜头编号")
    frame: str | None = Field(default=None, description="时间帧")
    visual: str | None = Field(
        default=None,
        description="视觉内容，需详细描述画面、色彩、光线、构图、人物动作、环境氛围等，不少于2句话",
    )
    sound: str | None = Field(
        default=None, description="声音内容，需详细描述背景音、对白、音效、情感氛围等"
    )
    watermark_text: str | None = Field(default=None, description="水印文字")
    subtitle_text: str | None = Field(default=None, description="旁白字幕")
    other_text: str | None = Field(default=None, description="其他文字信息")


class ShotGroup(BaseModel):
    id: str = Field(..., description="分镜编号")
    scene_script: str | None = Field(
        default=None,
        description="分镜脚本，需详细描述场景、动作、氛围、情感、环境、镜头语言等，不少于2-3句话",
    )
    visual_content: str | None = Field(
        default=None, description="画面内容，需具体描述视觉细节、色彩、光线、构图等"
    )
    audio_content: str | None = Field(
        default=None, description="音频内容，需具体描述声音细节、对白、音效、音乐等"
    )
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
    desc: str | None = Field(
        default=None,
        description="节点描述，需详细描述场景、情节、氛围、情感、人物关系等，不少于2-3句话",
    )
    desc_simple: str | None = Field(
        default=None,
        description="用最简短的话概括画面内容，尽量用主谓宾结构，用于快速理解画面内容，不要超过10个字",
    )
    core_attraction: str | None = Field(default=None, description="核心吸引点")
    hook_design: str | None = Field(default=None, description="钩子设计")
    pain_point: str | None = Field(default=None, description="痛点")
    value_preview: str | None = Field(default=None, description="价值预告")
    shot_group: list[ShotGroup] = Field(..., description="分镜组列表")


class FourPartOpening(BaseModel):
    content_desc: str | None = Field(
        default=None,
        description="开头内容描述，需详细描述场景、动作、氛围、情感、环境等，不少于2-3句话",
    )
    core_attraction: str | None = Field(default=None, description="核心吸引点")
    hook_design: str | None = Field(default=None, description="钩子设计")
    attraction_score: float | None = Field(default=None, description="吸引力评分")


class FourPartContinue(BaseModel):
    content_desc: str | None = Field(
        default=None,
        description="承接内容描述，需详细描述承接内容的情节、氛围、情感、转折等，不少于2-3句话",
    )
    pain_point: str | None = Field(default=None, description="痛点")
    value_preview: str | None = Field(default=None, description="价值预告")
    continue_score: float | None = Field(default=None, description="承接评分")


class FourPartCore(BaseModel):
    content_desc: str | None = Field(
        default=None,
        description="核心内容描述，需详细描述核心情节、场景、动作、情感、价值传递等，不少于2-3句话",
    )
    value_delivery: str | None = Field(default=None, description="价值传递")
    brand_placement: str | None = Field(default=None, description="品牌植入")
    value_score: float | None = Field(default=None, description="价值评分")


class FourPartSummary(BaseModel):
    content_desc: str | None = Field(
        default=None,
        description="结尾内容描述，需详细描述结尾场景、情感、总结、氛围等，不少于2-3句话",
    )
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


PROMPT = """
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
10. 每个 shot_info（镜头）对应的 frame 区间时长必须不小于2秒，如不足2秒请合并到前后镜头或调整分割，确保所有镜头时长≥2秒。
"""


class ExtractVideoScriptResult(BaseModel):
    """视频脚本提取结果"""

    structure: VideoStructure = Field(
        description="视频脚本提取结果",
    )


def extract_video_script(args: ExtractVideoScriptFCRequest):
    """视频脚本提取

    Args:
        args (ExtractVideoScriptFCRequest): 请求体
    """
    task_id = args.task_id
    update_task(
        task_id=task_id,
        tool="extract_video_script",
        status="processing",
        message="任务正在处理",
        request_body=args,
    )

    local_files = []  # 记录所有本地生成的文件
    try:
        video_path = utils.download_utils.download(
            url=args.video_url, file_basename=task_id
        )
        if not video_path or not os.path.exists(video_path):
            raise RuntimeError(f"视频下载失败: {args.video_url}")
        local_files.append(video_path)
        video_ext = os.path.splitext(video_path)[-1].lower()
        oss_key = f"toolbox/extract_video_script/{task_id}/input{video_ext}"
        utils.aliyun_oss_utils.upload(video_path, key=oss_key, acl="public-read")

        text_prompt = PROMPT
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

        # 7.1 提取所有ShotInfo的frame首帧时间点，抽帧图片并上传OSS
        # 先将response转为dict
        if isinstance(response, str):
            result_data = json.loads(response)
        elif hasattr(response, "dict"):
            result_data = response.dict()
        else:
            result_data = response
        # 遍历所有narrative_layer -> shot_group -> shot_info
        shot_images = []
        for node in result_data.get("narrative_layer", []):
            for group in node.get("shot_group", []):
                group_id = group.get("id", "")
                for shot in group.get("shot_info", []):
                    shot_id = shot.get("id", "")
                    frame_time = shot.get("frame")
                    if frame_time:
                        start_time = frame_time.split("-")[0].strip()
                        img_name = f"{task_id}_group{group_id}_shot{shot_id}.jpg"
                        img_path = os.path.join("/tmp", img_name)
                        ffmpeg_cmd = f"ffmpeg -y -ss {start_time} -i '{video_path}' -frames:v 1 -q:v 2 '{img_path}'"
                        os.system(ffmpeg_cmd)
                        if os.path.exists(img_path):
                            oss_img_key = (
                                f"toolbox/extract_video_script/{task_id}/img/{img_name}"
                            )
                            utils.aliyun_oss_utils.upload(
                                img_path, key=oss_img_key, acl="public-read"
                            )
                            shot_images.append(oss_img_key)
                            local_files.append(img_path)
        # 7.2 保存结构化结果到本地文件
        with open("result.json", "w", encoding="utf-8") as f:
            if isinstance(response, str):
                f.write(response)
            else:
                json.dump(response, f, ensure_ascii=False, indent=2)
        local_files.append("result.json")

        utils.aliyun_oss_utils.upload(
            local_path="result.json",
            key=f"toolbox/extract_video_script/{task_id}/result.json",
            acl="public-read",
        )

        insert_stmt = insert(ExtractVideoScriptTable).values(
            task_id=task_id,
            data=json.loads(response),
        )
        with utils.db_utils.get_session() as session:
            session.execute(insert_stmt)
            session.commit()

        logger.info(f"任务 {task_id} 运行成功, 结果: {response}")

        update_task(
            task_id=task_id,
            tool="extract_video_script",
            status="success",
            message="视频脚本提取成功",
            request_body=args,
            result_body=ExtractVideoScriptResult(
                structure=VideoStructure.model_validate_json(response)
            ),
        )
    except Exception as e:
        logger.exception(f"任务 {task_id} 运行失败: {e}")
        update_task(
            task_id=task_id,
            tool="extract_video_script",
            status="failed",
            message=f"运行失败: {e}",
            request_body=args,
            result_body=None,
        )
