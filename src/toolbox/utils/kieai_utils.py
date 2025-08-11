import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def kieai_create_task(
    api_key: str,
    prompt: str,
    style: str,
    title: str,
    custom_mode: bool = True,
    instrumental: bool = False,
    model: str = "V3_5",
    callback_url: str = None,
    negative_tags: str = None,
    api_url: str = "https://api.kie.ai/api/v1/generate",
):
    """
    向 Kie AI 创建音乐生成任务。
    返回API响应（dict）。
    """
    payload = {
        "prompt": prompt,
        "style": style,
        "title": title,
        "customMode": custom_mode,
        "instrumental": instrumental,
        "model": model,
    }
    if callback_url:
        payload["callBackUrl"] = callback_url
    if negative_tags:
        payload["negativeTags"] = negative_tags

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.proxies = {"http": None, "https": None}

    try:
        response = session.post(
            api_url,
            json=payload,
            headers=headers,
            timeout=(10, 30),
            proxies={"http": None, "https": None},
        )
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"HTTP {response.status_code}", "detail": response.text}
    except requests.exceptions.RequestException as e:
        return {"error": "request_exception", "detail": str(e)}
    except Exception as e:
        return {"error": "unknown_exception", "detail": str(e)}


def kieai_get_task_info(
    api_key: str,
    task_id: str,
    api_url_template: str = "https://api.kie.ai/api/v1/generate/record-info?taskId={task_id}",
):
    """
    查询 Kie AI 任务状态。
    返回API响应（dict）。
    """
    url = api_url_template.format(task_id=task_id)
    headers = {"Authorization": f"Bearer {api_key}"}
    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.proxies = {"http": None, "https": None}

    try:
        response = session.get(
            url,
            headers=headers,
            timeout=(10, 30),
            proxies={"http": None, "https": None},
        )
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"HTTP {response.status_code}", "detail": response.text}
    except requests.exceptions.RequestException as e:
        return {"error": "request_exception", "detail": str(e)}
    except Exception as e:
        return {"error": "unknown_exception", "detail": str(e)}


def kieai_get_timestamped_lyrics(
    api_key: str,
    task_id: str,
    audio_id: str,
    api_url: str = "https://api.kie.ai/api/v1/generate/get-timestamped-lyrics",
):
    """
    获取 Kie AI 生成任务的时间戳歌词。
    返回API响应（dict）。
    """
    payload = {"taskId": task_id, "audioId": audio_id}
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.proxies = {"http": None, "https": None}

    try:
        response = session.post(
            api_url,
            json=payload,
            headers=headers,
            timeout=(10, 30),
            proxies={"http": None, "https": None},
        )
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"HTTP {response.status_code}", "detail": response.text}
    except requests.exceptions.RequestException as e:
        return {"error": "request_exception", "detail": str(e)}
    except Exception as e:
        return {"error": "unknown_exception", "detail": str(e)}
