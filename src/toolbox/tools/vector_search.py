"""向量检索API"""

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
from fastapi.responses import JSONResponse
from typing import Optional

logger = logging.getLogger(__name__)

COLLECTION_NAME = "material_clip_demo"
VECTOR_DIM = 1024


class VectorSearchRequestBody(ToolboxRequestBody):
    query_text: Optional[str] = Field(None, description="检索文本（转embedding）")
    id: Optional[str] = Field(None, description="主键ID检索")
    filter: Optional[str] = Field(None, description="过滤条件，如 'price < 100'")
    topk: int = Field(default=5, description="返回结果数")
    partition: str = Field(default="test", description="检索分区")


class VectorSearchResult(BaseModel):
    doc_id: str = Field(..., description="文档ID")
    score: float = Field(..., description="相似度分数")
    text: str = Field("", description="检索片段文本")
    fields: dict = Field(default_factory=dict, description="原始字段")


class VectorSearchResponseBody(BaseModel):
    results: list[VectorSearchResult] = Field(..., description="检索结果列表")

    class Config:
        extra = "forbid"


def vector_search(args: VectorSearchRequestBody):
    """
    支持多种检索方式：向量检索、主键检索、带过滤
    """
    init_result = toolbox_init(args)
    if isinstance(init_result, ToolboxResponseBody):
        return init_result
    task_id, utils = init_result

    toolbox_update(
        tool="vector_search",
        code=202,
        message="任务正在处理",
        request_body=args,
        utils=utils,
    )

    try:
        dv_util = DashVectorUtils()
        # 调试输出：打印检索时的query_text和生成的sparse_vector
        query_text = args.query_text or ""
        logger.info(f"检索query_text: {query_text}")
        if args.query_text:
            embed_util = EmbeddingUtils()
            embedding = embed_util.client.embeddings.create(
                model="text-embedding-v4",
                input=args.query_text,
                dimensions=VECTOR_DIM,
                encoding_format="float",
            )
            if (
                hasattr(embedding, "data")
                and embedding.data
                and hasattr(embedding.data[0], "embedding")
            ):
                query_vector = embedding.data[0].embedding
            else:
                return toolbox_update(
                    tool="vector_search",
                    code=500,
                    message="embedding生成失败！",
                    request_body=args,
                    utils=utils,
                )
            # 支持过滤条件
            if args.filter:
                search_result = dv_util.query_with_filter(
                    collection_name=COLLECTION_NAME,
                    vector=query_vector,
                    filter=args.filter,
                    topk=args.topk,
                    output_fields=["key_frame_description"],
                    include_vector=False,
                    partition=args.partition,
                )
            else:
                search_result = dv_util.query_by_vector(
                    collection_name=COLLECTION_NAME,
                    vector=query_vector,
                    topk=args.topk,
                    output_fields=["key_frame_description"],
                    include_vector=False,
                    partition=args.partition,
                )
        # 3. 主键检索
        elif args.id:
            search_result = dv_util.query_by_id(
                collection_name=COLLECTION_NAME,
                id=args.id,
                topk=args.topk,
                output_fields=["key_frame_description"],
                include_vector=False,
                partition=args.partition,
            )
        # 4. 只用过滤条件检索（无query_text、无id）
        elif args.filter and not args.query_text and not args.id:
            search_result = dv_util.query_by_filter_only(
                collection_name=COLLECTION_NAME,
                filter=args.filter,
                topk=args.topk,
                output_fields=["key_frame_description"],
                include_vector=False,
                partition=args.partition,
            )
        else:
            return toolbox_update(
                tool="vector_search",
                code=400,
                message="缺少检索参数",
                request_body=args,
                utils=utils,
            )

        results = getattr(search_result, "output", []) or []
        logger.info(f"search_result: {search_result}")
        doc_scores = []
        for item in results:
            doc_id = getattr(item, "id", None) or (
                item.get("id") if isinstance(item, dict) else None
            )
            score = getattr(item, "score", None) or (
                item.get("score") if isinstance(item, dict) else None
            )
            if doc_id is not None and score is not None:
                doc_scores.append({"doc_id": doc_id, "score": score})
        resp = toolbox_update(
            tool="vector_search",
            code=200,
            message=f"检索成功，共{len(doc_scores)}条。",
            request_body=args,
            utils=utils,
        )
        return JSONResponse(content={**resp.model_dump(), "doc_scores": doc_scores})
    except Exception as e:
        logger.error(f"检索异常: {e}")
        return toolbox_update(
            tool="vector_search",
            code=500,
            message=f"检索异常: {e}",
            request_body=args,
            utils=utils,
        )
