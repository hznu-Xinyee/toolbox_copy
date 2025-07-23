"""app"""

from fastapi import FastAPI

from toolbox.tools.core_wrapper import CoreWrapperRequestBody, core_wrapper
from toolbox.tools.extract_video_script import (
    ExtractVideoScriptRequestBody,
    extract_video_script,
)
from toolbox.tools.get_video_link import (
    GetVideoLinkRequestBody,
    get_video_link,
)
from toolbox.tools.search_rednote_note import (
    SearchRednoteNoteRequestBody,
    search_rednote_note,
)
from toolbox.tools.search_tiktok_video import (
    SearchTikTokVideoRequestBody,
    search_tiktok_video,
)
from toolbox.tools.download_tiktok_video import (
    DownloadTikTokVideoRequestBody,
    download_tiktok_video,
)

from toolbox.tools.split_scene import SplitSceneRequestBody, split_scene

app = FastAPI()


@app.post("/search_tiktok_video/")
async def search_tiktok_video_api(item: SearchTikTokVideoRequestBody):
    return search_tiktok_video(item)


@app.post("/download_tiktok_video/")
async def download_tiktok_video_api(item: DownloadTikTokVideoRequestBody):
    return download_tiktok_video(item)


@app.post("/split_scene/")
async def split_scene_api(item: SplitSceneRequestBody):
    return split_scene(item)


@app.post("/core_wrapper/")
async def core_wrapper_api(item: CoreWrapperRequestBody):
    return core_wrapper(item)


@app.post("/get_video_link/")
async def get_video_link_api(item: GetVideoLinkRequestBody):
    return get_video_link(item)


@app.post("/extract_video_script/")
async def extract_video_script_api(request: ExtractVideoScriptRequestBody):
    return extract_video_script(request)


@app.post("/search_rednote_note/")
async def search_rednote_note_api(request: SearchRednoteNoteRequestBody):
    return search_rednote_note(request)
