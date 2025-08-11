"""数据库"""

from toolbox.models.database.task import TaskTable
from toolbox.models.database.tiktok_video import TikTokVideoTable
from toolbox.models.database.rednote_note import RednoteNoteTable
from toolbox.models.database.extract_video_script import ExtractVideoScriptTable
from toolbox.models.database.generate_mv import GenerateMVTable

__all__ = [
    "TaskTable",
    "TikTokVideoTable",
    "RednoteNoteTable",
    "ExtractVideoScriptTable",
    "GenerateMVTable",
]
