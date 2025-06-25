"""app"""

from fastapi import FastAPI
from toolbox.tools.collect_ad import collect_ad, CollectAdRequestBody

app = FastAPI()


@app.post("/collect_ad/")
async def collect_ad_api(item: CollectAdRequestBody):
    return collect_ad(item)
