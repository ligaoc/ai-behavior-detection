"""
测试 Pipeline 异步处理的问题
"""
import sys
sys.path.insert(0, ".")

import logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

from src.pipeline import DetectionPipeline, PipelineConfig

TEST_VIDEO = r"D:/商业转化/yolo+本地模型/scripts/test_h264.mp4"

def main():
    print("=" * 60)
    print("测试 Pipeline 异步处理")
    print("=" * 60)
    
    config = PipelineConfig(
        sample_interval=1.0,  # 每秒分析一帧
        device="cuda"
    )
    
    pipeline = DetectionPipeline(config)
    
    print(f"\n处理视频: {TEST_VIDEO}")
    response = pipeline.process_video(TEST_VIDEO)
    
    print(f"\n{'='*60}")
    print(f"处理完成，共 {len(response.results)} 个 VLM 分析帧")
    print(f"{'='*60}")
    
    for frame_result in response.results[:10]:  # 只看前 10 帧
        print(f"\n帧 {frame_result.frame_idx} (时间: {frame_result.timestamp:.2f}s)")
        for person in frame_result.persons:
            print(f"  人员 {person.person_id}: {person.behavior.behavior_type} ({person.behavior.confidence:.1%})")
            print(f"    描述: {person.behavior.description_cn}")
    
    print(f"\n{'='*60}")
    print("行为缓存内容:")
    for person_id, behavior in pipeline._behavior_cache.items():
        print(f"  人员 {person_id}: {behavior.behavior_type}")
    
    pipeline.shutdown()


if __name__ == "__main__":
    main()
