"""app"""

from fastapi import FastAPI

from toolbox.tools.search_tiktok_video import (
    SearchTikTokVideoRequestBody,
    search_tiktok_video,
)
from toolbox.tools.split_scene import SplitSceneRequestBody, split_scene
from toolbox.tools.core_wrapper import CoreWrapperRequestBody, core_wrapper
from toolbox.tools.get_video_link import (
    GetVideoLinkRequestBody,
    get_video_link,
)

app = FastAPI()


@app.post("/search_tiktok_video/")
async def search_tiktok_video_api(item: SearchTikTokVideoRequestBody):
    return search_tiktok_video(item)


@app.post("/split_scene/")
async def split_scene_api(item: SplitSceneRequestBody):
    return split_scene(item)


@app.post("/core_wrapper/")
async def core_wrapper_api(item: CoreWrapperRequestBody):
    return core_wrapper(item)


@app.post("/get_video_link/")
async def get_video_link_api(item: GetVideoLinkRequestBody):
    return get_video_link(item)
