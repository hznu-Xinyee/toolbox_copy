"""阿里云 OSS 配置"""

from pydantic import BaseModel


class AliyunOSSConfig(BaseModel):
    """阿里云 OSS 配置

    Attributes:
        access_key_id (str): Access Key ID
        access_key_secret (str): Access Key Secret
        region (str): OSS 区域
        bucket (str): OSS Bucket 名称
    """

    access_key_id: str
    access_key_secret: str
    region: str
    bucket: str
