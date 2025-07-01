"""app"""

from fastapi import FastAPI

from toolbox.tools.search_tiktok_video import (
    SearchTikTokVideoRequestBody,
    search_tiktok_video,
)
from toolbox.tools.split_scene import SplitSceneRequestBody, split_scene

app = FastAPI()


@app.post("/search_tiktok_video/")
async def search_tiktok_video_api(item: SearchTikTokVideoRequestBody):
    return search_tiktok_video(item)


@app.post("/split_scene/")
async def split_scene_api(item: SplitSceneRequestBody):
    return split_scene(item)
