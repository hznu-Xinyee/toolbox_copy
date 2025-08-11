import json
import logging
import os
import subprocess
import tempfile
from pydantic import BaseModel, Field
from toolbox.tools.common import update_task
from toolbox.utils.utils import utils

logger = logging.getLogger(__name__)


class MergeVideoMusicRequest(BaseModel):
    """视频拼接和音乐融合请求体"""

    task_id: str = Field(..., description="MV生成任务ID")
    video_urls: list[str] = Field(..., description="视频文件URL列表")
    music_url: str = Field(..., description="音乐文件URL")
    timestamped_lyrics: dict = Field(..., description="时间戳歌词数据")


class MergeVideoMusicResult(BaseModel):
    """视频拼接和音乐融合结果"""

    final_video_url: str = Field(..., description="最终视频的OSS下载链接")
    final_video_key: str = Field(..., description="最终视频在OSS上的路径")
    video_duration: float = Field(..., description="最终视频时长（秒）")
    music_duration: float = Field(..., description="音乐时长（秒）")


def get_first_lyric_start_time(timestamped_lyrics: dict) -> float:
    """
    获取第一句歌词的开始时间
    Args:
        timestamped_lyrics: 时间戳歌词数据
    Returns:
        float: 第一句歌词开始时间（秒）
    """
    try:
        # 解析时间戳歌词数据，找到第一句歌词的开始时间
        if isinstance(timestamped_lyrics, dict):
            # 检查是否有alignedWords字段（新的格式）
            aligned_words = timestamped_lyrics.get("alignedWords", [])
            if aligned_words and len(aligned_words) > 0:
                first_word = aligned_words[0]
                start_time = first_word.get("startS")
                if start_time is not None:
                    return float(start_time)  # startS已经是秒为单位

            # 如果是字典格式，查找第一个歌词的时间戳
            lyrics_data = timestamped_lyrics.get("data", {}).get("lyrics", [])
            if lyrics_data and len(lyrics_data) > 0:
                first_lyric = lyrics_data[0]
                # 根据实际数据结构调整字段名
                start_time = (
                    first_lyric.get("start_time")
                    or first_lyric.get("startTime")
                    or first_lyric.get("start")
                )
                if start_time is not None:
                    return float(start_time) / 1000.0  # 转换为秒

        # 如果上面的解析失败，尝试其他格式
        if isinstance(timestamped_lyrics, list) and len(timestamped_lyrics) > 0:
            first_lyric = timestamped_lyrics[0]
            start_time = (
                first_lyric.get("start_time")
                or first_lyric.get("startTime")
                or first_lyric.get("start")
            )
            if start_time is not None:
                return float(start_time) / 1000.0

        logger.warning("无法解析第一句歌词开始时间，使用默认值0")
        return 0.0
    except Exception as e:
        logger.warning(f"解析第一句歌词开始时间失败: {e}，使用默认值0")
        return 0.0


def merge_video_music(args: MergeVideoMusicRequest):
    """
    拼接视频片段并融合背景音乐
    Args:
        args (MergeVideoMusicRequest): 请求体
    """
    update_task(
        task_id=args.task_id,
        tool="merge_video_music",
        status="processing",
        message="视频拼接和音乐融合任务正在处理",
        request_body=args,
    )

    local_files = []
    temp_dir = None

    try:
        # 创建临时目录
        temp_dir = tempfile.mkdtemp()

        # 1. 下载MV脚本JSON
        mv_script_key = f"toolbox/RAP_MV/{args.task_id}/result.json"
        mv_script_local = os.path.join(temp_dir, f"mv_script_{args.task_id}.json")
        utils.aliyun_oss_utils.download(key=mv_script_key, local_path=mv_script_local)
        local_files.append(mv_script_local)

        # 读取MV脚本文件（目前未使用，但保留以备将来使用）
        # with open(mv_script_local, "r", encoding="utf-8") as f:
        #     mv_data = json.load(f)

        # 2. 下载时间戳歌词文件
        lyrics_key = (
            f"toolbox/RAP_MV/{args.task_id}/{args.task_id}_timestamped_lyrics.json"
        )
        lyrics_local = os.path.join(temp_dir, f"{args.task_id}_timestamped_lyrics.json")
        utils.aliyun_oss_utils.download(key=lyrics_key, local_path=lyrics_local)
        local_files.append(lyrics_local)

        with open(lyrics_local, "r", encoding="utf-8") as f:
            timestamped_lyrics = json.load(f)

        # 3. 下载音乐文件
        music_key = f"toolbox/RAP_MV/{args.task_id}/{args.task_id}.mp3"
        music_local = os.path.join(temp_dir, f"{args.task_id}.mp3")
        utils.aliyun_oss_utils.download(key=music_key, local_path=music_local)
        local_files.append(music_local)

        # 4. 获取第一句歌词开始时间
        first_lyric_start = get_first_lyric_start_time(timestamped_lyrics)
        logger.info(f"第一句歌词开始时间: {first_lyric_start}秒")

        # 5. 裁剪音乐（去掉前奏）
        music_trimmed_local = os.path.join(temp_dir, f"{args.task_id}_trimmed.mp3")
        local_files.append(music_trimmed_local)

        trim_cmd = [
            "ffmpeg",
            "-y",
            "-i",
            music_local,
            "-ss",
            str(first_lyric_start),
            "-c",
            "copy",
            music_trimmed_local,
        ]

        logger.info(f"执行音乐裁剪命令: {' '.join(trim_cmd)}")
        result = subprocess.run(trim_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"音乐裁剪失败: {result.stderr}")

        # 6. 下载所有视频片段
        video_segments = []
        video_index = 0
        batch_index = 0

        while True:
            video_key = f"toolbox/RAP_MV/{args.task_id}/{args.task_id}_video_{batch_index}_{video_index}.mp4"
            video_local = os.path.join(
                temp_dir, f"video_{batch_index}_{video_index}.mp4"
            )

            try:
                utils.aliyun_oss_utils.download(key=video_key, local_path=video_local)
                video_segments.append(video_local)
                local_files.append(video_local)
                video_index += 1
                logger.info(f"下载视频片段: {video_key}")
            except Exception:
                # 如果当前批次下载失败，尝试下一批次
                if video_index == 0:
                    # 如果批次0的第一个视频就失败，说明没有更多视频了
                    break
                else:
                    # 当前批次结束，尝试下一批次
                    batch_index += 1
                    video_index = 0
                    continue

        if not video_segments:
            raise RuntimeError("未找到任何视频片段")

        logger.info(f"找到 {len(video_segments)} 个视频片段")

        # 7. 创建视频片段列表文件
        video_list_file = os.path.join(temp_dir, "video_list.txt")
        local_files.append(video_list_file)

        with open(video_list_file, "w", encoding="utf-8") as f:
            for video_segment in video_segments:
                f.write(f"file '{video_segment}'\n")

        # 8. 拼接视频片段
        video_merged_local = os.path.join(temp_dir, f"{args.task_id}_merged.mp4")
        local_files.append(video_merged_local)

        merge_cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            video_list_file,
            "-c",
            "copy",
            video_merged_local,
        ]

        logger.info(f"执行视频拼接命令: {' '.join(merge_cmd)}")
        result = subprocess.run(merge_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"视频拼接失败: {result.stderr}")

        # 9. 获取视频时长
        duration_cmd = [
            "ffprobe",
            "-v",
            "quiet",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            video_merged_local,
        ]

        result = subprocess.run(duration_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"获取视频时长失败: {result.stderr}")

        video_duration = float(result.stdout.strip())
        logger.info(f"拼接后视频时长: {video_duration}秒")

        # 10. 获取音乐时长
        music_duration_cmd = [
            "ffprobe",
            "-v",
            "quiet",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            music_trimmed_local,
        ]

        result = subprocess.run(music_duration_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"获取音乐时长失败: {result.stderr}")

        music_duration = float(result.stdout.strip())
        logger.info(f"裁剪后音乐时长: {music_duration}秒")

        # 11. 如果音乐比视频长，需要循环或裁剪音乐
        if music_duration < video_duration:
            # 音乐太短，需要循环
            music_looped_local = os.path.join(temp_dir, f"{args.task_id}_looped.mp3")
            local_files.append(music_looped_local)

            # 计算需要循环的次数
            loop_count = int(video_duration / music_duration) + 1

            loop_cmd = [
                "ffmpeg",
                "-y",
                "-stream_loop",
                str(loop_count - 1),  # ffmpeg的循环次数是0-based
                "-i",
                music_trimmed_local,
                "-t",
                str(video_duration),
                "-c",
                "copy",
                music_looped_local,
            ]

            logger.info(f"执行音乐循环命令: {' '.join(loop_cmd)}")
            result = subprocess.run(loop_cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise RuntimeError(f"音乐循环失败: {result.stderr}")

            final_music = music_looped_local
        else:
            # 音乐足够长，直接使用
            final_music = music_trimmed_local

        # 12. 融合视频和音乐
        final_video_local = os.path.join(temp_dir, f"{args.task_id}_final.mp4")
        local_files.append(final_video_local)

        # 使用ffmpeg将音乐作为背景音乐添加到视频中
        # -map 0:v 选择第一个输入（视频）的视频流
        # -map 1:a 选择第二个输入（音乐）的音频流
        # -shortest 以最短的输入为准
        fusion_cmd = [
            "ffmpeg",
            "-y",
            "-i",
            video_merged_local,
            "-i",
            final_music,
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-shortest",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            final_video_local,
        ]

        logger.info(f"执行视频音乐融合命令: {' '.join(fusion_cmd)}")
        result = subprocess.run(fusion_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"视频音乐融合失败: {result.stderr}")

        # 13. 上传最终视频到OSS
        final_video_key = f"toolbox/RAP_MV/{args.task_id}/{args.task_id}_final.mp4"
        utils.aliyun_oss_utils.upload(
            local_path=final_video_local, key=final_video_key, acl="public-read"
        )

        # 14. 获取最终视频的下载链接
        final_video_url = utils.aliyun_oss_utils.get_url(final_video_key)

        logger.info(f"任务 {args.task_id} 视频拼接和音乐融合成功")

        result_data = MergeVideoMusicResult(
            final_video_url=final_video_url,
            final_video_key=final_video_key,
            video_duration=video_duration,
            music_duration=music_duration,
        )

        update_task(
            task_id=args.task_id,
            tool="merge_video_music",
            status="success",
            message="视频拼接和音乐融合成功",
            request_body=args,
            result_body=result_data,
        )

        return {
            "final_video_url": final_video_url,
            "final_video_key": final_video_key,
            "video_duration": video_duration,
            "music_duration": music_duration,
        }

    except Exception as e:
        logger.exception(f"任务 {args.task_id} 视频拼接和音乐融合失败: {e}")
        update_task(
            task_id=args.task_id,
            tool="merge_video_music",
            status="failed",
            message=f"视频拼接和音乐融合失败: {e}",
            request_body=args,
            result_body=None,
        )
        return {"error": "merge_failed", "detail": str(e)}

    finally:
        # 清理本地文件
        for file_path in local_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                logger.warning(f"清理文件失败 {file_path}: {e}")

        # 清理临时目录
        if temp_dir and os.path.exists(temp_dir):
            try:
                import shutil

                shutil.rmtree(temp_dir)
            except Exception as e:
                logger.warning(f"清理临时目录失败 {temp_dir}: {e}")
