import os
import dashvector


class DashVectorUtils:
    """
    DashVector 客户端工具
    """

    def __init__(self, api_key: str | None = None, endpoint: str | None = None):
        """
        初始化 DashVector Client
        """
        self.api_key = api_key or os.getenv("DASHVECTOR_API_KEY")
        self.endpoint = endpoint or os.getenv("DASHVECTOR_ENDPOINT")
        if not self.api_key or not self.endpoint:
            raise RuntimeError(
                "DashVector api_key 和 endpoint 不能为空，请检查环境变量或参数！"
            )
        self.client = dashvector.Client(api_key=self.api_key, endpoint=self.endpoint)

    def create_collection(
        self,
        name: str,
        dimension: int,
        metric: str = "dotproduct",
        dtype: type = float,
        fields_schema: dict | None = None,
        timeout: int = 10,
        **kwargs,
    ):
        """
        创建 Collection，支持自定义字段、距离度量、数据类型、超时等
        """
        if fields_schema is None:
            fields_schema = {}
        resp = self.client.create(
            name=name,
            dimension=dimension,
            metric=metric,
            dtype=dtype,
            fields_schema=fields_schema,
            timeout=timeout,
            **kwargs,
        )
        if getattr(resp, "code", 0) != 0:
            raise RuntimeError(
                f"DashVector create_collection 失败: {getattr(resp, 'message', 'unknown error')}"
            )
        return resp

    def describe_collection(self, name: str):
        """
        获取 Collection 描述信息
        """
        resp = self.client.describe(name=name)
        if getattr(resp, "code", 0) != 0:
            raise RuntimeError(
                f"DashVector describe_collection 失败: {getattr(resp, 'message', 'unknown error')}"
            )
        return resp

    def get_collection(self, name: str):
        """
        获取 Collection 对象
        """
        col = self.client.get(name=name)
        if col is None:
            raise RuntimeError(
                f"DashVector get_collection 失败: {getattr(col, 'message', 'unknown error')}"
            )
        return col

    def list_collections(self):
        """
        获取 Collection 列表
        """
        collections = self.client.list()
        if collections is None:
            raise RuntimeError("DashVector list_collections 失败")
        return collections

    def delete_collection(self, name: str):
        """
        删除 Collection
        """
        resp = self.client.delete(name=name)
        if getattr(resp, "code", 0) != 0:
            raise RuntimeError(
                f"DashVector delete_collection 失败: {getattr(resp, 'message', 'unknown error')}"
            )
        return resp

    def collection_stats(self, name: str):
        """
        获取 Collection 统计信息
        """
        col = self.get_collection(name)
        resp = col.stats()
        if getattr(resp, "code", 0) != 0:
            raise RuntimeError(
                f"DashVector collection_stats 失败: {getattr(resp, 'message', 'unknown error')}"
            )
        return resp

    def insert_doc(self, collection_name: str, docs, async_req: bool = False):
        """
        插入Doc，支持单条/批量/异步，兼容Doc对象、tuple、dict等多种格式
        Args:
            collection_name (str): collection 名称
            docs: Doc对象、tuple、dict或其列表，详见DashVector官方文档
            async_req (bool): 是否异步插入
        Returns:
            插入结果（同步为DashVectorResponse，异步为Future）
        """
        col = self.get_collection(collection_name)
        try:
            ret = col.insert(docs, async_req=async_req)
            return ret
        except Exception as e:
            raise RuntimeError(f"DashVector insert_doc 失败: {e}")

    def query_doc(
        self,
        collection_name: str,
        vector=None,
        id=None,
        topk: int = 10,
        filter: str | None = None,
        include_vector: bool = False,
        partition: str | None = None,
        output_fields: list | None = None,
        sparse_vector: dict | None = None,
        rerank=None,
        async_req: bool = False,
    ):
        """
        检索Doc，支持向量检索、ID检索、过滤、重排序等功能
        Args:
            collection_name (str): collection 名称
            vector: 查询向量，支持list、np.ndarray、VectorQuery、dict格式
            id (str): 查询ID
            topk (int): 返回结果数量
            filter (str): 过滤条件
            include_vector (bool): 是否返回向量
            partition (str): 分区名称
            output_fields (list): 返回字段列表
            sparse_vector (dict): 稀疏向量
            rerank: 重排序器
            async_req (bool): 是否异步查询
        Returns:
            查询结果（同步为DashVectorResponse，异步为Future）
        """
        if output_fields is None:
            output_fields = []
        if sparse_vector is None:
            sparse_vector = {}
        if filter is None:
            filter = ""
        if partition is None:
            partition = ""
        col = self.get_collection(collection_name)
        try:
            ret = col.query(
                vector=vector,
                id=id,
                topk=topk,
                filter=filter,
                include_vector=include_vector,
                partition=partition,
                output_fields=output_fields,
                sparse_vector=sparse_vector,
                rerank=rerank,
                async_req=async_req,
            )
            return ret
        except Exception as e:
            raise RuntimeError(f"DashVector query_doc 失败: {e}")

    def query_by_vector(
        self,
        collection_name: str,
        vector,
        topk: int = 10,
        output_fields: list | None = None,
        include_vector: bool = False,
        partition: str | None = None,
    ):
        """
        根据向量进行相似性检索
        Args:
            collection_name (str): collection 名称
            vector: 查询向量
            topk (int): 返回结果数量
            output_fields (list): 仅返回指定字段
            include_vector (bool): 是否返回向量
        Returns:
            查询结果
        """
        if output_fields is None:
            output_fields = []
        return self.query_doc(
            collection_name=collection_name,
            vector=vector,
            topk=topk,
            output_fields=output_fields,
            include_vector=include_vector,
            partition=partition,
        )

    def query_by_id(
        self,
        collection_name: str,
        id: str,
        topk: int = 10,
        output_fields: list | None = None,
        include_vector: bool = False,
        partition: str | None = None,
    ):
        """
        根据主键（对应的向量）进行相似性检索
        Args:
            collection_name (str): collection 名称
            id (str): 查询ID
            topk (int): 返回结果数量
            output_fields (list): 仅返回指定字段
            include_vector (bool): 是否返回向量
        Returns:
            查询结果
        """
        if output_fields is None:
            output_fields = []
        return self.query_doc(
            collection_name=collection_name,
            id=id,
            topk=topk,
            output_fields=output_fields,
            include_vector=include_vector,
            partition=partition,
        )

    def query_with_filter(
        self,
        collection_name: str,
        vector=None,
        id: str | None = None,
        filter: str | None = None,
        topk: int = 100,
        output_fields: list | None = None,
        include_vector: bool = False,
        partition: str | None = None,
    ):
        """
        带过滤条件的相似性检索
        Args:
            collection_name (str): collection 名称
            vector: 查询向量（可选）
            id (str): 查询ID（可选）
            filter (str): 过滤条件，如 'age > 18'
            topk (int): 返回结果数量
            output_fields (list): 仅返回指定字段
            include_vector (bool): 是否返回向量
        Returns:
            查询结果
        """
        if output_fields is None:
            output_fields = []
        if filter is None:
            filter = ""
        return self.query_doc(
            collection_name=collection_name,
            vector=vector,
            id=id,
            filter=filter,
            topk=topk,
            output_fields=output_fields,
            include_vector=include_vector,
            partition=partition,
        )

    def query_by_filter_only(
        self,
        collection_name: str,
        filter: str | None,
        topk: int = 100,
        output_fields: list | None = None,
        include_vector: bool = False,
        partition: str | None = None,
    ):
        """
        仅通过过滤条件进行匹配查询（不传入向量和ID）
        Args:
            collection_name (str): collection 名称
            filter (str): 过滤条件，如 'age > 18'
            topk (int): 返回结果数量
            output_fields (list): 仅返回指定字段
            include_vector (bool): 是否返回向量
        Returns:
            查询结果
        """
        if output_fields is None:
            output_fields = []
        if filter is None:
            filter = ""
        return self.query_doc(
            collection_name=collection_name,
            filter=filter,
            topk=topk,
            output_fields=output_fields,
            include_vector=include_vector,
            partition=partition,
        )

    def query_with_sparse_vector(
        self,
        collection_name: str,
        vector,
        sparse_vector: dict | None,
        topk: int = 10,
        output_fields: list | None = None,
        include_vector: bool = False,
    ):
        """
        带有稀疏向量的向量检索（用于关键词权重表示）
        Args:
            collection_name (str): collection 名称
            vector: 查询向量
            sparse_vector (dict): 稀疏向量，如 {1: 0.3, 20: 0.7}
            topk (int): 返回结果数量
            output_fields (list): 仅返回指定字段
            include_vector (bool): 是否返回向量
        Returns:
            查询结果
        """
        if output_fields is None:
            output_fields = []
        if sparse_vector is None:
            sparse_vector = {}
        return self.query_doc(
            collection_name=collection_name,
            vector=vector,
            sparse_vector=sparse_vector,
            topk=topk,
            output_fields=output_fields,
            include_vector=include_vector,
        )

    def query_with_advanced_params(
        self,
        collection_name: str,
        vector,
        is_linear: bool = False,
        ef: int = 1000,
        radius: float = 0.53,
        topk: int = 10,
        output_fields: list | None = None,
        include_vector: bool = False,
    ):
        """
        向量检索高级参数
        Args:
            collection_name (str): collection 名称
            vector: 查询向量
            is_linear (bool): 是否使用线性搜索
            ef (int): 搜索参数
            radius (float): 搜索半径
            topk (int): 返回结果数量
            output_fields (list): 仅返回指定字段
            include_vector (bool): 是否返回向量
        Returns:
            查询结果
        """
        if output_fields is None:
            output_fields = []
        from dashvector import VectorQuery

        vector_query = VectorQuery(
            vector=vector, is_linear=is_linear, ef=ef, radius=radius
        )
        return self.query_doc(
            collection_name=collection_name,
            vector=vector_query,
            topk=topk,
            output_fields=output_fields,
            include_vector=include_vector,
        )

    def query_multi_vectors(
        self,
        collection_name: str,
        vectors: dict,
        sparse_vectors: dict | None = None,
        rerank=None,
        topk: int = 20,
        output_fields: list | None = None,
        include_vector: bool = False,
    ):
        """
        多向量检索
        Args:
            collection_name (str): collection 名称
            vectors (dict): 向量字典，如 {"title": VectorQuery(...), "content": VectorQuery(...)}
            sparse_vectors (dict): 稀疏向量字典，如 {"abstruct": SparseVectorQuery(...)}
            rerank: 重排序器，如 RrfRanker(rank_constant=100)
            topk (int): 返回结果数量
            output_fields (list): 仅返回指定字段
            include_vector (bool): 是否返回向量
        Returns:
            查询结果
        """
        if sparse_vectors is None:
            sparse_vectors = {}
        if output_fields is None:
            output_fields = []
        return self.query_doc(
            collection_name=collection_name,
            vector=vectors,
            sparse_vector=sparse_vectors,
            rerank=rerank,
            topk=topk,
            output_fields=output_fields,
            include_vector=include_vector,
        )
