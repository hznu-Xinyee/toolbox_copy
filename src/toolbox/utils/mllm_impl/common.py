"""构建对话"""

from pydantic import BaseModel


class Content(BaseModel):
    """内容

    Attributes:
        type (str): 内容类型, 可选值包括
            - text: 文本
            - image: 图片
            - video: 视频
        content (str): 内容本身
            - 如果 type 是 text, 则 content 是文本内容
            - 如果 type 是 image, 则 content 是图片的本地路径
            - 如果 type 是 video, 则 content 是视频的本地路径
    """

    type: str
    content: str


class Message(BaseModel):
    """单条消息

    Attributes:
        role (str): 角色, 可选值包括
            - system: 系统
            - user: 用户
            - assistant: 助手
        content (list[Content]): 内容
    """

    role: str
    contents: list[Content]
