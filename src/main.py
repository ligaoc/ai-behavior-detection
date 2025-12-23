"""
Main entry point for the AI Behavior Detection System.
"""
import argparse
import json
import logging
import sys

from src.config import load_config, setup_logging
from src.pipeline import DetectionPipeline


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="AI 行为检测系统 - 基于 YOLO11 + Qwen3-VL-8B"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    # detect 命令
    detect_parser = subparsers.add_parser("detect", help="检测视频中的人员行为")
    detect_parser.add_argument(
        "video_path",
        type=str,
        help="视频文件路径"
    )
    detect_parser.add_argument(
        "-c", "--config",
        type=str,
        default="configs/config.yaml",
        help="配置文件路径"
    )
    detect_parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="输出 JSON 文件路径"
    )
    detect_parser.add_argument(
        "-i", "--interval",
        type=float,
        default=None,
        help="VLM 抽帧间隔（秒）"
    )
    
    # serve 命令
    serve_parser = subparsers.add_parser("serve", help="启动 API 服务")
    serve_parser.add_argument(
        "-c", "--config",
        type=str,
        default="configs/config.yaml",
        help="配置文件路径"
    )
    serve_parser.add_argument(
        "-H", "--host",
        type=str,
        default=None,
        help="服务主机地址"
    )
    serve_parser.add_argument(
        "-p", "--port",
        type=int,
        default=None,
        help="服务端口"
    )
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        sys.exit(1)
    
    # 加载配置
    config = load_config(args.config)
    setup_logging(config.logging)
    
    logger = logging.getLogger(__name__)
    
    if args.command == "detect":
        # 执行检测
        logger.info(f"开始检测视频: {args.video_path}")
        
        pipeline_config = config.to_pipeline_config()
        
        # 覆盖抽帧间隔
        if args.interval is not None:
            pipeline_config.sample_interval = args.interval
        
        pipeline = DetectionPipeline(pipeline_config)
        
        try:
            result = pipeline.process_video(args.video_path)
            
            # 输出结果
            result_json = result.to_json()
            
            if args.output:
                with open(args.output, 'w', encoding='utf-8') as f:
                    f.write(result_json)
                logger.info(f"结果已保存到: {args.output}")
            else:
                print(result_json)
            
            # 打印摘要
            logger.info("=" * 50)
            logger.info("检测摘要:")
            for person_id, description in result.summary.items():
                logger.info(f"  {description}")
            logger.info("=" * 50)
            
        except Exception as e:
            logger.error(f"检测失败: {str(e)}")
            sys.exit(1)
    
    elif args.command == "serve":
        # 启动 API 服务
        from src.api import run_server
        
        host = args.host or config.api.host
        port = args.port or config.api.port
        
        logger.info(f"启动 API 服务: http://{host}:{port}")
        run_server(host=host, port=port)


if __name__ == "__main__":
    main()
