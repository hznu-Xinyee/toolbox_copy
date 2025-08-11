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
from toolbox.tools.generate_lyrics import (
    GenerateLyricsFCRequest,
    generate_Lyrics,
)
from toolbox.tools.generate_music import GenerateMusicRequest, generate_music
from toolbox.tools.generate_video import GenerateVideoRequest, generate_video
from toolbox.tools.generate_video_fast import (
    GenerateVideoFastRequest,
    generate_video_fast,
)
from toolbox.tools.merge_video_music import MergeVideoMusicRequest, merge_video_music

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


@fc.post("/generate_lyrics/")
async def generate_lyrics_api(request: GenerateLyricsFCRequest):
    return generate_Lyrics(request)


@fc.post("/generate_music/")
async def generate_music_api(request: GenerateMusicRequest):
    return generate_music(request)


@fc.post("/generate_video/")
async def generate_video_api(request: GenerateVideoRequest):
    return generate_video(request)


@fc.post("/generate_video_fast/")
async def generate_video_fast_api(request: GenerateVideoFastRequest):
    return generate_video_fast(request)


@fc.post("/merge_video_music/")
async def merge_video_music_api(request: MergeVideoMusicRequest):
    return merge_video_music(request)
