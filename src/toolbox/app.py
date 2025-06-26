"""app"""

from fastapi import FastAPI

from toolbox.tools.search_tiktok_video import (
    SearchTikTokVideoRequestBody,
    search_tiktok_video,
)

app = FastAPI()


@app.post("/search_tiktok_video/")
async def search_tiktok_video_api(item: SearchTikTokVideoRequestBody):
    return search_tiktok_video(item)
