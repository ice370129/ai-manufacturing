#!/usr/bin/env python3
"""
main.py - 图纸自动解析智能体 v0.4.1 (修复版)
修复内容：
1. 修复COMPETITION_MODEL_NAME未定义错误
2. 修复性能报告生成逻辑
"""

# ========== 编码修复 ==========
import sys
import os
import io

# 设置标准输出的编码为UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 设置环境变量
os.environ['PYTHONIOENCODING'] = 'utf-8'
os.environ['PYTHONUTF8'] = '1'

# 对于Windows，设置默认编码
if sys.platform.startswith('win'):
    try:
        import _locale

        _locale._getdefaultlocale_backup = _locale._getdefaultlocale
        _locale._getdefaultlocale = lambda *args: ('zh_CN', 'utf-8')
    except:
        pass

# ========== 导入基础模块 ==========
import json
import time
import argparse
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

# 导入配置
from config import (
    SYSTEM_MODE,
    MODEL_PROVIDER,
    MODEL_NAME,
    ZHIPU_API_KEY,
    KNOWLEDGE_BASE_ENABLED,
    RULE_ENGINE_ENABLED,
    DATABASE_ENABLED,
    INPUT_DRAWINGS_FOLDER,
    OUTPUT_RESULTS_FOLDER,
    OUTPUT_REPORTS_FOLDER,
    OUTPUT_PROCESS_CARDS_FOLDER,
    OUTPUT_DEBUG_FOLDER,
    DATA_DIR,
    KNOWLEDGE_BASE_DIR,
    CORPUS_DIR,
    BATCH_SIZE,
    MAX_RETRIES,
    ENABLE_DETERMINISTIC,
    DETERMINISTIC_SEED,
    AUTO_SAVE_TO_DATABASE,
    ENABLE_MANUAL_REVIEW,
    ENABLE_PERFORMANCE_REPORT,
    ENABLE_PROCESS_CARD_GENERATION,
    ENABLE_CORPUS_MANAGER,
    COMPETITION_ENABLED,
    COMPETITION_MODEL_NAME,  # 添加这个导入
    MAX_CONCURRENT_REQUESTS
)

# 导入工具模块
try:
    from utils.deterministic import set_all_seeds
except ImportError:
    # 如果deterministic模块不存在，提供一个简单的替代
    def set_all_seeds(seed=42):
        import random
        import numpy as np
        import torch
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        print(f"✅ 随机种子已固定: {seed}")


def setup_directories():
    """创建必要的目录结构"""
    directories = [
        INPUT_DRAWINGS_FOLDER,
        OUTPUT_RESULTS_FOLDER,
        OUTPUT_REPORTS_FOLDER,
        OUTPUT_PROCESS_CARDS_FOLDER,
        OUTPUT_DEBUG_FOLDER,
        DATA_DIR,
        KNOWLEDGE_BASE_DIR,
        CORPUS_DIR
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        print(f"  - 确保目录存在: {directory}")

    return True


def init_system():
    """初始化系统组件"""
    print("[1/5] 正在初始化系统组件...")

    components = {}

    # 动态导入核心模块，避免循环导入

    # 1. 图纸解析器
    print("  🔧 初始化图纸解析器...")
    from core.drawing_parser import DrawingParser
    components["parser"] = DrawingParser(max_concurrent=MAX_CONCURRENT_REQUESTS)

    # 2. 知识库
    components["knowledge_base"] = None
    if KNOWLEDGE_BASE_ENABLED:
        print("  🧠 初始化知识库...")
        try:
            from core.knowledge_base import KnowledgeBase
            components["knowledge_base"] = KnowledgeBase()
        except Exception as e:
            print(f"  ⚠ 知识库初始化失败: {e}")

    # 3. 规则引擎
    components["rule_engine"] = None
    if RULE_ENGINE_ENABLED:
        print("  ⚙️ 初始化规则引擎...")
        from core.rule_engine import RuleEngine
        components["rule_engine"] = RuleEngine(knowledge_base=components["knowledge_base"])

    # 4. 数据集成
    components["data_integration"] = None
    if DATABASE_ENABLED:
        print("  🗄️ 初始化数据集成...")
        try:
            from core.data_integration import DataIntegration
            components["data_integration"] = DataIntegration()
        except Exception as e:
            print(f"  ⚠ 数据集成初始化失败: {e}")

    # 5. 语料库管理器
    components["corpus_manager"] = None
    if ENABLE_CORPUS_MANAGER:
        print("  📚 初始化语料库管理器...")
        try:
            from core.corpus_manager import CorpusManager
            components["corpus_manager"] = CorpusManager()
        except Exception as e:
            print(f"  ⚠ 语料库管理器初始化失败: {e}")

    print("  ✅ 系统组件初始化完成")
    return components


def get_drawing_files(folder_path):
    """获取图纸文件列表"""
    supported_formats = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
    files = []

    if not os.path.exists(folder_path):
        print(f"⚠ 输入目录不存在: {folder_path}")
        return files

    for file in os.listdir(folder_path):
        if file.lower().endswith(supported_formats):
            files.append(os.path.join(folder_path, file))

    return sorted(files)  # 排序确保顺序一致


def process_single_drawing(parser, drawing_path, output_folder, prompt_type="default"):
    """处理单张图纸"""
    drawing_file = os.path.basename(drawing_path)

    # 记录开始时间
    start_time = time.time()

    # 根据文件名选择提示词类型
    if "装配" in drawing_file and prompt_type == "default":
        actual_prompt_type = "assembly_drawing"
    elif "零件" in drawing_file and prompt_type == "default":
        actual_prompt_type = "part_drawing"
    else:
        actual_prompt_type = prompt_type

    # 解析图纸
    print(f"  📄 解析: {drawing_file}")
    json_result = parser.parse_to_json(drawing_path, prompt_type=actual_prompt_type)

    processing_time = time.time() - start_time

    result_entry = {
        "source_file": drawing_file,
        "source_path": drawing_path,
        "processing_time_seconds": round(processing_time, 2),
        "success": bool(json_result),
        "parsed_data": json_result,
        "timestamp": datetime.now().isoformat(),
        "prompt_type": actual_prompt_type
    }

    # 保存结果
    if json_result:
        output_filename = f"{os.path.splitext(drawing_file)[0]}_result.json"
        output_path = os.path.join(output_folder, output_filename)

        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(json_result, f, indent=2, ensure_ascii=False)
            print(f"    💾 结果已保存: {output_filename}")
        except Exception as e:
            print(f"    ❌ 保存失败: {e}")

    status_icon = "✅" if json_result else "❌"
    print(f"    {status_icon} 解析完成，耗时: {processing_time:.2f} 秒")

    return result_entry


def sequential_process_drawings(parser, drawing_files, output_folder, prompt_type="default"):
    """顺序处理图纸（避免API频率限制）"""
    print(f"[2/5] 开始批量处理，共 {len(drawing_files)} 张 (顺序处理)")

    results = []
    total_start_time = time.time()

    for idx, drawing_path in enumerate(drawing_files, 1):
        result = process_single_drawing(
            parser,
            drawing_path,
            output_folder,
            prompt_type
        )
        results.append(result)

    total_time = time.time() - total_start_time
    print(f"\n  批量处理完成，总计耗时: {total_time:.2f} 秒")

    return results, total_time


def generate_process_cards(components, results):
    """生成工艺卡片"""
    if not ENABLE_PROCESS_CARD_GENERATION:
        return []

    print("[3/5] 生成工艺卡片...")

    process_cards = []

    for result in results:
        if not result["success"]:
            continue

        drawing_data = result["parsed_data"]
        drawing_file = result["source_file"]

        print(f"  🛠️ 生成工艺卡片: {drawing_file}")

        # 1. 分析特征
        features = []
        if components["rule_engine"]:
            try:
                features = components["rule_engine"].analyze_drawing_features(drawing_data)
            except Exception as e:
                print(f"  ⚠ 特征分析失败: {e}")

        # 2. 匹配规则
        matched_rules = []
        if components["rule_engine"]:
            try:
                matched_rules = components["rule_engine"].match_process_rules(features)
            except Exception as e:
                print(f"  ⚠ 规则匹配失败: {e}")

        # 3. 生成工艺卡片
        process_card = None
        if components["rule_engine"]:
            try:
                process_card = components["rule_engine"].generate_process_card(drawing_data, matched_rules)

                # 保存工艺卡片
                if process_card:
                    output_path = components["rule_engine"].save_process_card(process_card)
                    process_cards.append({
                        "source_file": drawing_file,
                        "process_card": process_card,
                        "output_path": output_path
                    })
            except Exception as e:
                print(f"  ⚠ 工艺卡片生成失败: {e}")

        # 4. 保存到知识库
        if components["knowledge_base"] and process_card:
            try:
                # 注意：add_case内部会打印消息，这里不需要再打印
                components["knowledge_base"].add_case(drawing_data, process_card)
            except Exception as e:
                print(f"  ⚠ 保存到知识库失败: {e}")

    print(f"  ✅ 生成 {len(process_cards)} 张工艺卡片")
    return process_cards


def save_to_database(components, results, process_cards):
    """保存到数据库"""
    if not DATABASE_ENABLED or not components["data_integration"]:
        return []

    print("[4/5] 保存到数据库...")

    saved_ids = []

    for i, result in enumerate(results):
        if not result["success"]:
            continue

        drawing_data = result["parsed_data"]
        source_file = result["source_file"]

        # 检查是否有对应的工艺卡片
        process_card = None
        for pc in process_cards:
            if pc["source_file"] == result["source_file"]:
                process_card = pc.get("process_card", {})
                break

        # 保存图纸数据
        if components["data_integration"]:
            try:
                success, part_id = components["data_integration"].save_parsed_data(
                    drawing_data, source_file
                )
                if success and part_id > 0:
                    saved_ids.append(part_id)

                    # 如果有工艺卡片，也保存
                    if process_card:
                        components["data_integration"].save_process_card(part_id, process_card)
            except Exception as e:
                print(f"  ⚠ 保存到数据库失败: {e}")

    print(f"  ✅ 保存 {len(saved_ids)} 条记录到数据库")
    return saved_ids


def generate_performance_report(results, total_time, process_cards_count, saved_to_db_count):
    """生成性能报告"""
    if not ENABLE_PERFORMANCE_REPORT:
        return None

    print("[5/5] 生成性能报告...")

    successful_parses = [r for r in results if r["success"]]
    failed_parses = [r for r in results if not r["success"]]

    # 计算各阶段时间
    parse_times = [r["processing_time_seconds"] for r in results if r["success"]]
    avg_parse_time = sum(parse_times) / len(parse_times) if parse_times else 0

    # 找出最快和最慢的
    fastest_file = ""
    slowest_file = ""
    if results:
        fastest_file = min(results, key=lambda x: x["processing_time_seconds"])["source_file"]
        slowest_file = max(results, key=lambda x: x["processing_time_seconds"])["source_file"]

    report = {
        "report_time": datetime.now().isoformat(),
        "summary": {
            "total_drawings_processed": len(results),
            "successful_parses": len(successful_parses),
            "failed_parses": len(failed_parses),
            "success_rate_percent": round((len(successful_parses) / len(results)) * 100, 2) if results else 0,
            "total_processing_time_seconds": round(total_time, 2),
            "avg_time_per_drawing_seconds": round(avg_parse_time, 2),
            "fastest_processing_time": round(min(parse_times), 2) if parse_times else 0,
            "slowest_processing_time": round(max(parse_times), 2) if parse_times else 0,
            "fastest_file": fastest_file,
            "slowest_file": slowest_file,
            "process_cards_generated": process_cards_count,
            "records_saved_to_db": saved_to_db_count
        },
        "detailed_results": results
    }

    # 保存报告
    report_filename = f"performance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    report_path = os.path.join(OUTPUT_REPORTS_FOLDER, report_filename)

    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"  💾 报告已保存: {report_path}")

    # 控制台输出
    print("\n" + "=" * 60)
    print("【系统执行简报】")
    print(f"  处理图纸总数: {report['summary']['total_drawings_processed']} 张")
    print(f"  成功解析: {report['summary']['successful_parses']} 张")
    print(f"  解析成功率: {report['summary']['success_rate_percent']}%")
    print(f"  总耗时: {report['summary']['total_processing_time_seconds']} 秒")
    print(f"  平均每张: {report['summary']['avg_time_per_drawing_seconds']} 秒")
    if fastest_file:
        print(f"  最快: {report['summary']['fastest_processing_time']} 秒 ({report['summary']['fastest_file']})")
    if slowest_file:
        print(f"  最慢: {report['summary']['slowest_processing_time']} 秒 ({report['summary']['slowest_file']})")
    print(f"  生成工艺卡片: {report['summary']['process_cards_generated']} 张")
    print(f"  数据库记录: {report['summary']['records_saved_to_db']} 条")

    # 10张图预估
    avg_time = report['summary']['avg_time_per_drawing_seconds']
    if avg_time > 0:
        estimated_10 = avg_time * 10
        status = "✅" if estimated_10 <= 60 else "⚠"
        print(f"  (预估) 10张图时间: ~{estimated_10:.1f} 秒 {status}")

        # 性能改进建议
        if estimated_10 > 60:
            print(f"\n  💡 性能改进建议:")
            if COMPETITION_ENABLED:
                print(f"  1. 当前已在竞赛模式，可优化图片压缩")
                print(f"  2. 调整并发数为: {MAX_CONCURRENT_REQUESTS}")
                print(f"  3. 检查网络延迟")
            else:
                print(f"  1. 切换到竞赛环境({COMPETITION_MODEL_NAME})，速度可提升5-10倍")
                print(f"  2. 优化图片压缩，减少网络传输时间")
                print(f"  3. 使用更高级的API套餐，提高并发限制")

    print("=" * 60)

    return report, report_path


def main():
    """主函数"""
    print("\n" + "=" * 60)
    print(f"图纸自动解析智能体 v0.4.1 (AI Ready语料库版) - 系统启动")
    print(f"模型: {MODEL_NAME}")
    print(f"竞赛模式: {'启用' if COMPETITION_ENABLED else '禁用'}")
    print("=" * 60)

    # 解析命令行参数
    parser = argparse.ArgumentParser(description="图纸自动解析智能体 v0.4.1")
    parser.add_argument("--input", type=str, default=INPUT_DRAWINGS_FOLDER,
                        help="输入图纸目录路径")
    parser.add_argument("--prompt", type=str, default="default",
                        choices=["default", "assembly_drawing", "part_drawing"],
                        help="提示词类型")
    parser.add_argument("--seed", type=int, default=DETERMINISTIC_SEED,
                        help="随机种子")
    parser.add_argument("--concurrent", type=int, default=MAX_CONCURRENT_REQUESTS,
                        help="并发处理数量")
    parser.add_argument("--no-corpus", action="store_true", default=False,
                        help="禁用语料库标准化")

    args = parser.parse_args()

    # 0. 设置确定性
    if ENABLE_DETERMINISTIC:
        set_all_seeds(seed=args.seed)
        print(f"✅ 启用确定性模式，种子: {args.seed}")

    # 1. 创建目录
    setup_directories()

    # 2. 初始化系统
    components = init_system()

    # 3. 获取图纸文件
    drawing_files = get_drawing_files(args.input)
    if not drawing_files:
        print(f"⚠ 在 {args.input} 中未找到图片文件")
        return

    # 4. 批量处理图纸（顺序处理避免频率限制）
    results, total_time = sequential_process_drawings(
        components["parser"],
        drawing_files,
        OUTPUT_RESULTS_FOLDER,
        prompt_type=args.prompt
    )

    if not results:
        print("未处理任何图纸，程序退出")
        return

    # 5. 生成工艺卡片
    process_cards = generate_process_cards(components, results)

    # 6. 保存到数据库
    saved_ids = save_to_database(components, results, process_cards)

    # 7. 生成性能报告
    report, report_path = generate_performance_report(
        results,
        total_time,
        len(process_cards),
        len(saved_ids)
    )

    # 8. 关闭数据库连接
    if components["data_integration"]:
        components["data_integration"].close()

    print("\n" + "=" * 60)
    print("系统执行完毕")
    print(f"解析结果: {OUTPUT_RESULTS_FOLDER}")
    print(f"工艺卡片: {OUTPUT_PROCESS_CARDS_FOLDER}")
    print(f"性能报告: {report_path if report else '未生成'}")
    print("=" * 60)


if __name__ == "__main__":
    main()