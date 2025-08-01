"""数据库"""

from toolbox.models.database.task import TaskTable
from toolbox.models.database.tiktok_video import TikTokVideoTable
from toolbox.models.database.search_rednote_note import SearchRednoteNoteTable
from toolbox.models.database.extract_video_script import ExtractVideoScriptTable

__all__ = [
    "TaskTable",
    "TikTokVideoTable",
    "SearchRednoteNoteTable",
    "ExtractVideoScriptTable",
]
