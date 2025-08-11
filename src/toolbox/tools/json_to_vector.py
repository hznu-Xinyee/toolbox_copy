"""JSON批量入库向量"""

import os
import glob
import json
import logging
from pydantic import BaseModel, Field
from toolbox.tools.common import (
    ToolboxRequestBody,
    ToolboxResponseBody,
    toolbox_init,
    toolbox_update,
)
from toolbox.utils.embedding_utils import EmbeddingUtils
from toolbox.utils.dashvector_utils import DashVectorUtils
from dashvector import Doc

logger = logging.getLogger(__name__)


# ===== 数据结构定义 =====
class JsonToVectorRequestBody(ToolboxRequestBody):
    json_dir: str = Field(..., description="json文件目录")
    partition: str = Field(default="test", description="入库分区")


class JsonToVectorResponseBody(BaseModel):
    count: int = Field(..., description="成功入库的json数量")
    dashvector_result: str = Field(..., description="DashVector返回信息")

    class Config:
        extra = "forbid"


# ===== 常量定义 =====
COLLECTION_NAME = "material_clip_demo"
VECTOR_DIM = 1024
# 稠密向量字段
DENSE_FIELDS = [
    "key_frame_description",
    "narrative_arc",
    "usage_suggestion",
    "scene_category",
    "visual_style",
    "object_interaction",
    "text_content",
]


# ===== 主处理函数 =====
def json_to_vector(args: JsonToVectorRequestBody) -> ToolboxResponseBody:
    """
    批量读取json文件，拼接多字段生成embedding，批量写入DashVector
    """
    # 初始化任务
    init_result = toolbox_init(args)
    if isinstance(init_result, ToolboxResponseBody):
        return init_result
    task_id, utils = init_result

    toolbox_update(
        tool="json_to_vector",
        code=202,
        message="任务正在处理",
        request_body=args,
        utils=utils,
    )

    try:
        JSON_DIR = args.json_dir
        PARTITION = args.partition
        # 1. 获取所有json文件路径
        json_files = sorted(glob.glob(os.path.join(JSON_DIR, "*.json")))
        if not json_files:
            return toolbox_update(
                tool="json_to_vector",
                code=400,
                message=f"目录下未找到json文件: {JSON_DIR}",
                request_body=args,
                utils=utils,
            )
        # 2. 拼接多字段生成embedding输入
        embed_util = EmbeddingUtils()
        embeddings = embed_util.embed_json_files_batch(
            json_paths=json_files,
            text_fields=DENSE_FIELDS,
            model="text-embedding-v4",
            dimensions=VECTOR_DIM,
            encoding_format="float",
            batch_size=10,
        )
        # 3. 创建DashVector collection（如不存在）
        dv_util = DashVectorUtils()
        collections = dv_util.list_collections()
        if COLLECTION_NAME not in collections:
            dv_util.create_collection(
                name=COLLECTION_NAME, dimension=VECTOR_DIM, metric="dotproduct"
            )
        # 4. 批量构造Doc对象并入库
        docs = []
        for json_path, embedding in zip(json_files, embeddings):
            with open(json_path, "r", encoding="utf-8") as f:
                json_info = json.load(f)
            doc_id = os.path.basename(json_path)
            docs.append(Doc(id=doc_id, vector=embedding, fields=json_info))
        collection = dv_util.get_collection(COLLECTION_NAME)
        # 分批插入，每批最多10条
        BATCH_SIZE = 10
        ret = []
        for i in range(0, len(docs), BATCH_SIZE):
            batch = docs[i : i + BATCH_SIZE]
            ret.append(collection.insert(batch, partition=PARTITION))
        # 返回标准响应体
        return toolbox_update(
            tool="json_to_vector",
            code=200,
            message=f"成功获取信息，共{len(docs)}条。请查看结果: {ret}",
            request_body=args,
            utils=utils,
        )
    except Exception as e:
        logger.error(f"批量入库异常: {e}")
        return toolbox_update(
            tool="json_to_vector",
            code=500,
            message=f"批量入库异常: {e}",
            request_body=args,
            utils=utils,
        )
