#!/usr/bin/env python
"""
启动 AI 行为检测 API 服务
"""
import os
import logging
import uvicorn
from src.config import load_config, setup_logging


def main():
    config = load_config()
    setup_logging(config.logging)
    
    # 抑制OpenCV/FFmpeg的h264解码警告
    # 这些警告通常是由于网络流不稳定或编码参数不兼容导致的
    # 不影响功能，但会产生大量日志
    if hasattr(config, 'video') and hasattr(config.video, 'stream'):
        if getattr(config.video.stream, 'suppress_ffmpeg_warnings', False):
            # 设置OpenCV日志级别为ERROR，抑制WARNING
            os.environ['OPENCV_LOG_LEVEL'] = 'ERROR'
            os.environ['OPENCV_VIDEOIO_DEBUG'] = '0'
            
            # 设置FFmpeg日志级别
            os.environ['OPENCV_FFMPEG_LOGLEVEL'] = '-8'  # quiet
            
            logging.getLogger('libav').setLevel(logging.ERROR)
            logging.getLogger('h264').setLevel(logging.ERROR)
    
    uvicorn.run(
        "src.api.server:app",
        host=config.api.host,
        port=config.api.port,
        workers=config.api.workers,
        reload=False
    )


if __name__ == "__main__":
    main()
