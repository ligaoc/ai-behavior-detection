#!/usr/bin/env python
"""
启动 AI 行为检测 API 服务
"""
import uvicorn
from src.config import load_config, setup_logging


def main():
    config = load_config()
    setup_logging(config.logging)
    
    uvicorn.run(
        "src.api.server:app",
        host=config.api.host,
        port=config.api.port,
        workers=config.api.workers,
        reload=False
    )


if __name__ == "__main__":
    main()
