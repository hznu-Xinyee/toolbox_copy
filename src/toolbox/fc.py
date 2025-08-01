"""app"""

from fastapi import FastAPI

from toolbox.tools.core_wrapper import CoreWrapperFCRequest, core_wrapper
from toolbox.tools.extract_video_script import (
    ExtractVideoScriptFCRequest,
    extract_video_script,
)
from toolbox.tools.search_rednote_note import (
    SearchRednoteNoteFCRequest,
    search_rednote_note,
)
from toolbox.tools.search_tiktok_video import (
    SearchTikTokVideoFCRequest,
    search_tiktok_video,
)
from toolbox.tools.download_tiktok_video import (
    DownloadTikTokVideoFCRequest,
    download_tiktok_video,
)
from toolbox.tools.divide_material import (
    DivideMaterialFCRequest,
    divide_material,
)

fc = FastAPI()


@fc.post("/search_tiktok_video/")
async def search_tiktok_video_api(item: SearchTikTokVideoFCRequest):
    return search_tiktok_video(item)


@fc.post("/download_tiktok_video/")
async def download_tiktok_video_api(item: DownloadTikTokVideoFCRequest):
    return download_tiktok_video(item)


@fc.post("/core_wrapper/")
async def core_wrapper_api(item: CoreWrapperFCRequest):
    return core_wrapper(item)


@fc.post("/extract_video_script/")
async def extract_video_script_api(request: ExtractVideoScriptFCRequest):
    return extract_video_script(request)


@fc.post("/search_rednote_note/")
async def search_rednote_note_api(request: SearchRednoteNoteFCRequest):
    return search_rednote_note(request)


@fc.post("/divide_material/")
async def divide_material_api(request: DivideMaterialFCRequest):
    return divide_material(request)
