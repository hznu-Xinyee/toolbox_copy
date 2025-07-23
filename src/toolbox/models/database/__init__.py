"""数据库"""

from toolbox.models.database.task import TaskTable
from toolbox.models.database.search_tiktok_video import SearchTikTokVideoTable
from toolbox.models.database.download_tiktok_video import DownloadTikTokVideoTable
from toolbox.models.database.search_rednote_note import SearchRednoteNoteTable
from toolbox.models.database.get_video_link import GetVideoLinkTable
from toolbox.models.database.extract_video_script import ExtractVideoScriptTable

__all__ = [
    "TaskTable",
    "SearchTikTokVideoTable",
    "DownloadTikTokVideoTable",
    "SearchRednoteNoteTable",
    "GetVideoLinkTable",
    "ExtractVideoScriptTable",
]
