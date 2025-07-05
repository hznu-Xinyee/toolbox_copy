"""GCP 配置"""

from pydantic import BaseModel


class GCPConfig(BaseModel):
    """GCP 配置

    Attributes:
        project_id (str): project_id
        api_key (str): api_key
    """

    project_id: str
    api_key: str
