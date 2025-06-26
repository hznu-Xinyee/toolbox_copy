"""app"""

from fastapi import FastAPI

from toolbox.tools.collect_ad import CollectAdRequestBody, collect_ad

app = FastAPI()


@app.post("/collect_ad/")
async def collect_ad_api(item: CollectAdRequestBody):
    return collect_ad(item)
