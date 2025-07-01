"""分割视频场景"""

import logging
import os

from scenedetect import (
    AdaptiveDetector,
    detect,
    open_video,
    split_video_ffmpeg,
)
from scenedetect.video_splitter import is_ffmpeg_available

from toolbox.tools.common import (
    ToolboxRequestBody,
    ToolboxResponseBody,
    toolbox_init,
    toolbox_update,
)

logger = logging.getLogger(__name__)


class SplitSceneRequestBody(ToolboxRequestBody):
    """分割视频场景请求体

    Attributes:
        oss_input_path (str): 视频输入路径
        oss_output_path (str): 输出目录
        min_duration (int): 最小场景持续时间（秒）
    """

    oss_input_path: str
    oss_output_path: str
    min_duration: int = 3


def split_scene(args: SplitSceneRequestBody) -> ToolboxResponseBody:
    """分割视频场景

    Args:
        args (SplitSceneRequestBody): 请求体.

    Returns:
        ToolboxResponseBody: 工具箱响应体
    """
    init_result = toolbox_init(args)
    if isinstance(init_result, ToolboxResponseBody):
        return init_result
    task_id, utils = init_result

    toolbox_update(
        task_id=task_id,
        tool="split_scene",
        code=202,
        message="任务正在处理",
        request_body=args,
        utils=utils,
    )

    try:
        if not is_ffmpeg_available():
            raise RuntimeError("ffmpeg 不存在或未找到")

        video_oss_paths = [
            it
            for it in utils.aliyun_oss_utils.expand_keys(args.oss_input_path)
            if it.lower().endswith(
                (
                    ".mp4",
                    ".avi",
                    ".mov",
                    ".mkv",
                    ".flv",
                    ".wmv",
                    ".webm",
                )
            )
        ]
        if not video_oss_paths:
            logger.error(f"未发现视频文件: {args.oss_input_path}")
            return toolbox_update(
                task_id=task_id,
                tool="split_scene",
                code=404,
                message=f"未发现视频文件: {args.oss_input_path}",
                request_body=args,
                utils=utils,
            )

        all_success = True
        for video_oss_path in video_oss_paths:
            try:
                logger.info(f"开始处理视频: {video_oss_path}")
                video_basename = os.path.basename(video_oss_path)
                video_stem, video_extension = os.path.splitext(video_basename)
                utils.aliyun_oss_utils.download(
                    key=video_oss_path, local_path=video_basename
                )
                output_dir = video_stem
                os.makedirs(output_dir, exist_ok=True)
                video_frame_rate = open_video(video_basename).frame_rate
                min_scene_len = video_frame_rate * args.min_duration
                scene_list = detect(
                    video_basename,
                    AdaptiveDetector(min_scene_len=min_scene_len),
                    start_in_scene=True,
                )
                logger.info(f"检测到 {len(scene_list)} 个场景")
                if split_video_ffmpeg(video_basename, scene_list, output_dir) != 0:
                    logger.error(f"分割视频失败: {video_basename}")
                    return toolbox_update(
                        task_id=task_id,
                        tool="split_scene",
                        code=500,
                        message=f"分割视频失败: {video_basename}",
                        request_body=args,
                        utils=utils,
                    )
                else:
                    logger.info(
                        f"已分割视频: {video_basename}, 共 {len(scene_list)} 个场景"
                    )

                for local_video in os.listdir(output_dir):
                    local_video_path = os.path.join(output_dir, local_video)
                    if os.path.isfile(local_video_path):
                        oss_video_path = os.path.join(
                            args.oss_output_path, output_dir, local_video
                        )
                        utils.aliyun_oss_utils.upload(
                            local_path=local_video_path,
                            key=oss_video_path,
                        )
                        logger.info(f"已上传视频片段到 {oss_video_path}")
                logger.info(f"已处理完成视频: {video_oss_path}")
            except Exception as e:
                logger.error(f"处理视频 {video_oss_path} 失败: {e}")
                all_success = False

        if all_success:
            return toolbox_update(
                task_id=task_id,
                tool="split_scene",
                code=200,
                message="分割视频场景成功",
                request_body=args,
                utils=utils,
            )
        else:
            return toolbox_update(
                task_id=task_id,
                tool="split_scene",
                code=206,
                message="部分视频分割失败, 请查看日志获取详情",
                request_body=args,
                utils=utils,
            )
    except Exception as e:
        logger.error(f"分割视频场景失败: {e}")
        return toolbox_update(
            task_id=task_id,
            tool="split_scene",
            code=500,
            message=f"分割视频场景失败: {e}",
            request_body=args,
            utils=utils,
        )
