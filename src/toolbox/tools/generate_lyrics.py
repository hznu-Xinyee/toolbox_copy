import json
import logging
import os
import uuid
from pydantic import BaseModel, Field

from toolbox.tools.common import update_task
from toolbox.utils.mllm_impl.common import Content, Message
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)

MLLM_MODEL = "gemini-2.5-flash"


class GenerateLyricsRequest(BaseModel):
    """MV生成请求体"""

    Product_brief: str = Field(
        ...,
        description="营销视频需求描述，如：华为问界汽车，优点是智能座舱和自动驾驶，制作一个嘻哈风格的营销视频脚本",
    )


class GenerateLyricsFCRequest(GenerateLyricsRequest):
    pass


class LyricSegment(BaseModel):
    """歌词片段"""

    lyric: str = Field(..., description="一句歌词")
    video_prompt: str = Field(..., description="与歌词对应的视频场景提示")


class GenerateLyricsResult(BaseModel):
    """MV生成结果"""

    title: str = Field(..., description="视频脚本标题")
    lyrics_and_prompts: list[LyricSegment] = Field(
        ..., description="歌词和对应的视频提示列表"
    )


PROMPT = """
你是一个专业的嘻哈MV脚本策划师。请根据用户的营销视频需求，创作一个包含8-10段歌词的嘻哈风格MV脚本。你的创作风格应参考以下优秀模板：

歌词模板：
全场焦点 on me, C位灯光聚
肌肤自带光芒 不必靠滤镜
ASTRALUXE, that's the key
星尘焕能 a new beat

每天熬夜加班？皮肤暗沉发黄？
别慌！冰岛极光藻的魔力
"微光粒子"包裹 That's the technology
"伪素颜"的天花板 just one click

Yo, 别再犹豫 别再等待
你的发光时代 now it's coming alive
点击下方链接 get in the groove!

要求：
1. 歌词前两句不能出现品牌名称和产品名称。
2. 歌词内容要直接针对用户痛点，然后引出产品优势和技术卖点，并出现品牌名称。
3. 歌词中必须包含产品或品牌的具体信息，并适当融入少量英文，增强嘻哈感。
4. 歌词结尾需要强烈地引导客户点击视频下方的链接。
5. 除了歌词，你必须为每一句歌词提供一个具体的、具有营销带货关联性的视频场景提示(video_prompt)。
6. 只输出一个标准的JSON对象，不要输出任何注释、解释、markdown、代码块。
7. 输出JSON的格式必须包含以下字段：
   - "title": "视频脚本标题"
   - "lyrics_and_prompts": [
     {{
        "lyric": "歌词内容1",
        "video_prompt": "视频场景提示1"
     }},
     ...
   ]

用户需求：{user_Product_brief}
"""


def generate_Lyrics(args: GenerateLyricsFCRequest):
    """歌词生成
    Args:
        args (GenerateLyricsFCRequest): 请求体
    """
    task_id = str(uuid.uuid4())
    update_task(
        task_id=task_id,
        tool="generate_lyrics",
        status="processing",
        message="任务正在处理",
        request_body=args,
    )
    local_files = []  # 记录所有本地生成的文件
    try:
        # 调用大模型生成嘻哈脚本
        text_Product_brief = PROMPT.format(user_Product_brief=args.Product_brief)
        messages = [
            Message(
                role="user",
                contents=[Content(type="text", content=text_Product_brief)],
            )
        ]
        response = utils.mllm_utils.get_response(
            model=MLLM_MODEL,
            messages=messages,
            response_format=GenerateLyricsResult,
        )
        if not response:
            raise RuntimeError("MLLM 生成结果为空")
        # 保存结果到本地文件
        result_file = f"mv_script_{task_id}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            if isinstance(response, str):
                f.write(response)
            else:
                json.dump(response, f, ensure_ascii=False, indent=2)
        local_files.append(result_file)
        # 上传结果文件到OSS
        utils.aliyun_oss_utils.upload(
            local_path=result_file,
            key=f"toolbox/RAP_MV/{task_id}/result.json",
            acl="public-read",
        )
        logger.info(f"任务 {task_id} 运行成功, 结果: {response}")
        update_task(
            task_id=task_id,
            tool="generate_lyrics",
            status="success",
            message="歌词脚本生成成功",
            request_body=args,
            result_body=GenerateLyricsResult.model_validate_json(response)
            if isinstance(response, str)
            else response,
        )
        # 返回体中包含task_id
        return {
            "task_id": task_id,
            **(json.loads(response) if isinstance(response, str) else response),
        }
    except Exception as e:
        logger.exception(f"任务 {task_id} 运行失败: {e}")
        update_task(
            task_id=task_id,
            tool="generate_lyrics",
            status="failed",
            message=f"运行失败: {e}",
            request_body=args,
            result_body=None,
        )
    finally:
        # 清理本地文件
        for file_path in local_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                logger.warning(f"清理文件失败 {file_path}: {e}")
