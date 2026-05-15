#!/usr/bin/env python3
"""
core/drawing_parser.py - 图纸解析器模块 v0.4.2
功能：调用多模态大模型解析工程图纸，提取结构化信息
改进：增强JSON解析容错性，修复尾随逗号问题
核心类：DrawingParser - 图纸解析器
"""

import os
import sys
import base64
import json
import re
import time
import threading
import json5
from typing import Dict, Any, Optional, List
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import (
    ZHIPU_API_KEY,
    MODEL_NAME,
    MAX_TOKENS,
    TEMPERATURE,
    PROMPT_TEMPLATES,
    MAX_RETRIES,
    RETRY_DELAY,
    API_TIMEOUT,
    ENABLE_CORPUS_MANAGER
)

try:
    from zhipuai import ZhipuAI

    ZHIPUAI_AVAILABLE = True
except ImportError:
    print("⚠ 未安装zhipuai库，请运行: pip install zhipuai")
    ZHIPUAI_AVAILABLE = False
    ZhipuAI = None

# 动态导入语料库管理器
try:
    from core.corpus_manager import CorpusManager

    CORPUS_MANAGER_AVAILABLE = True
except ImportError:
    CORPUS_MANAGER_AVAILABLE = False
    CorpusManager = None


class DrawingParser:
    """
    图纸解析器 - 核心类 v0.4.2

    功能：
    1. 将图片编码为base64
    2. 调用AI模型解析图纸
    3. 提取结构化信息
    4. 使用语料库标准化结果
    5. 增强JSON解析容错性
    """

    def __init__(self, api_key: str = None, model_name: str = None, max_concurrent: int = 1):
        """
        初始化图纸解析器

        参数：
        api_key: API密钥
        model_name: 模型名称
        max_concurrent: 最大并发请求数
        """
        # 检查zhipuai库是否安装
        if not ZHIPUAI_AVAILABLE:
            raise ImportError("zhipuai库未安装，请运行: pip install zhipuai")

        # 设置API密钥和模型
        self.api_key = api_key or ZHIPU_API_KEY
        self.model_name = model_name or MODEL_NAME

        if not self.api_key or self.api_key == "你的智谱API密钥":
            raise ValueError("请先在config.py中设置正确的ZHIPU_API_KEY")

        # 初始化AI客户端
        self.client = ZhipuAI(api_key=self.api_key)

        # 并发控制
        self.max_concurrent = max_concurrent
        self.semaphore = threading.Semaphore(max_concurrent)
        self.last_request_time = 0
        self.request_interval = 3.0  # 请求间隔3秒，避免429

        # 指数退避参数
        self.initial_retry_delay = 1.0
        self.max_retry_delay = 10.0
        self.backoff_factor = 2.0

        # 初始化语料库管理器
        self.corpus_manager = None
        if ENABLE_CORPUS_MANAGER and CORPUS_MANAGER_AVAILABLE:
            try:
                self.corpus_manager = CorpusManager()
            except Exception as e:
                print(f"  ⚠ 语料库管理器初始化失败: {e}")

        # 打印初始化信息
        print(f"  🔧 图纸解析器初始化完成")
        print(f"     - 模型: {self.model_name}")
        print(f"     - 并发数: {max_concurrent}")
        print(f"     - 请求间隔: {self.request_interval}秒")
        if self.corpus_manager:
            print(f"     - AI Ready语料库: 已加载")

    def _wait_for_next_request(self):
        """等待下一次请求，避免频率限制"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time

        if time_since_last < self.request_interval:
            wait_time = self.request_interval - time_since_last
            time.sleep(wait_time)

        self.last_request_time = time.time()

    def _calculate_retry_delay(self, attempt: int) -> float:
        """计算指数退避延迟时间"""
        delay = self.initial_retry_delay * (self.backoff_factor ** (attempt - 1))
        return min(delay, self.max_retry_delay)

    def _encode_image_to_base64(self, image_path: str) -> str:
        """
        将图片文件编码为base64字符串

        参数：
        image_path: 图片文件路径

        返回：
        base64编码的字符串
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"图片文件不存在: {image_path}")

        try:
            with open(image_path, "rb") as image_file:
                image_data = image_file.read()
                return base64.b64encode(image_data).decode('utf-8')
        except Exception as e:
            raise IOError(f"图片编码失败: {e}")

    def _clean_json_response(self, raw_text: str) -> str:
        """
        清理API返回的文本，提取纯净的JSON - 增强修复版

        修复：AI返回的JSON中常有尾随逗号，如：[{},] 或 {...},}
        """
        if not raw_text or not isinstance(raw_text, str):
            return ""

        # 1. 去除首尾空白
        text = raw_text.strip()

        # 2. 去除Markdown代码块标记
        text = re.sub(r'^```(?:json)?\s*', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\s*```$', '', text)

        # 3. 去除多余的首尾引号
        text = text.strip('"\'').strip()

        # 4. 检查是否是有效的JSON开头
        if not text.startswith('{') and not text.startswith('['):
            # 尝试查找第一个{或[
            brace_pos = text.find('{')
            bracket_pos = text.find('[')

            if brace_pos != -1 and (bracket_pos == -1 or brace_pos < bracket_pos):
                text = text[brace_pos:]
            elif bracket_pos != -1:
                text = text[bracket_pos:]

        # 5. 增强修复：修复尾随逗号等常见JSON格式错误
        text = self._advanced_json_fix(text)

        return text

    def _advanced_json_fix(self, json_text: str) -> str:
        """高级JSON修复，专门处理AI返回的格式错误"""
        if not json_text:
            return ""

        text = json_text

        # 修复1: 修复对象结尾的尾随逗号：{...},} -> {...}}
        text = re.sub(r',\s*}', '}', text)

        # 修复2: 修复数组结尾的尾随逗号：[...},] -> [...] 或 {...},] -> ...}]
        text = re.sub(r',\s*\]', ']', text)

        # 修复3: 修复无引号的键
        # 查找模式: { 键: 值 } -> { "键": 值 }
        def quote_keys(match):
            key = match.group(1)
            return f'"{key}":'

        # 修复对象中无引号的键
        text = re.sub(r'(\{|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', quote_keys, text)

        # 修复4: 修复对象开始处无引号的键
        text = re.sub(r'{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'{"\1":', text)

        # 修复5: 尝试修复字符串值缺少引号的情况
        # 查找模式: : 值, 或 : 值} 但值不是数字、true、false、null
        def quote_string_values(match):
            colon = match.group(1)
            value = match.group(2)

            # 如果是数字，保持原样
            if re.match(r'^-?\d+(\.\d+)?$', value):
                return f'{colon}{value}'
            # 如果是布尔值或null，保持原样
            if value.lower() in ['true', 'false', 'null']:
                return f'{colon}{value}'
            # 如果是数组或对象，保持原样
            if value.startswith('[') or value.startswith('{'):
                return f'{colon}{value}'
            # 否则加上引号
            return f'{colon}"{value}"'

        # 使用更精确的正则表达式
        text = re.sub(r'(:)\s*([^",{}\[\]\s][^,}\]\s]*)', quote_string_values, text)

        # 修复6: 修复单引号
        text = text.replace("'", '"')

        # 修复7: 修复中文冒号
        text = text.replace("：", ":")

        # 修复8: 修复中文逗号
        text = text.replace("，", ",")

        # 修复9: 修复中文括号
        text = text.replace("（", "(").replace("）", ")")

        # 修复10: 修复缺失的大括号
        open_braces = text.count('{')
        close_braces = text.count('}')

        if open_braces > close_braces:
            text += '}' * (open_braces - close_braces)
        elif close_braces > open_braces:
            # 移除多余的}
            for _ in range(close_braces - open_braces):
                last_closing = text.rfind('}')
                if last_closing != -1:
                    text = text[:last_closing] + text[last_closing + 1:]

        # 修复11: 修复缺失的中括号
        open_brackets = text.count('[')
        close_brackets = text.count(']')

        if open_brackets > close_brackets:
            text += ']' * (open_brackets - close_brackets)
        elif close_brackets > open_brackets:
            # 移除多余的]
            for _ in range(close_brackets - open_brackets):
                last_closing = text.rfind(']')
                if last_closing != -1:
                    text = text[:last_closing] + text[last_closing + 1:]

        return text

    def _call_glm_api(self, image_base64: str, prompt: str, **kwargs) -> Dict[str, Any]:
        """
        调用AI模型API

        参数：
        image_base64: base64编码的图片
        prompt: 提示词文本
        **kwargs: 其他API参数

        返回：
        解析后的字典结果
        """
        try:
            # 准备API参数
            max_tokens = kwargs.get('max_tokens', MAX_TOKENS)
            temperature = kwargs.get('temperature', TEMPERATURE)

            # 调用API
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_base64}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=max_tokens,
                temperature=temperature,
            )

            # 提取响应文本
            result_text = response.choices[0].message.content
            return {"success": True, "text": result_text}

        except Exception as e:
            error_msg = str(e)
            # 如果是认证错误，给出更友好的提示
            if "authentication" in error_msg.lower() or "auth" in error_msg.lower():
                error_msg = "API认证失败，请检查API密钥是否正确"

            # 如果是频率限制
            if "429" in error_msg or "rate limit" in error_msg.lower():
                return {"success": False, "error": error_msg, "rate_limit": True}

            return {"success": False, "error": error_msg}

    def _parse_json_with_fallback(self, json_text: str) -> Dict[str, Any]:
        """
        使用多种方法解析JSON，提高容错性

        参数：
        json_text: JSON格式的文本

        返回：
        解析后的字典
        """
        if not json_text:
            return {}

        # 方法0: 尝试修复常见的JSON格式错误
        fixed_json = self._advanced_json_fix(json_text)

        # 方法1: 尝试标准JSON解析
        try:
            parsed_data = json.loads(fixed_json)
            # 对解析结果进行校正
            parsed_data = self._correct_common_errors(parsed_data)
            return parsed_data
        except json.JSONDecodeError as e1:
            error1 = str(e1)

            # 方法2: 尝试json5解析（支持更宽松的JSON）
            try:
                parsed_data = json5.loads(fixed_json)
                parsed_data = self._correct_common_errors(parsed_data)
                return parsed_data
            except Exception as e2:
                error2 = str(e2)

                # 方法3: 尝试逐行修复
                try:
                    lines = fixed_json.split('\n')
                    fixed_lines = []

                    for line in lines:
                        # 进一步修复尾随逗号
                        line = re.sub(r',\s*}', '}', line)
                        line = re.sub(r',\s*\]', ']', line)
                        # 修复无引号的键
                        line = re.sub(r'(\{|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', line)
                        fixed_lines.append(line)

                    fixed_json_2 = '\n'.join(fixed_lines)

                    # 再次尝试标准JSON解析
                    try:
                        parsed_data = json.loads(fixed_json_2)
                        parsed_data = self._correct_common_errors(parsed_data)
                        return parsed_data
                    except:
                        # 尝试json5
                        try:
                            parsed_data = json5.loads(fixed_json_2)
                            parsed_data = self._correct_common_errors(parsed_data)
                            return parsed_data
                        except:
                            pass
                except:
                    pass

                # 方法4: 尝试提取最长的有效JSON片段
                try:
                    # 查找可能的JSON对象
                    json_pattern = r'\{[^{}]*?\}'
                    matches = re.findall(json_pattern, fixed_json, re.DOTALL)

                    if matches:
                        # 尝试解析每个匹配
                        for match in matches:
                            try:
                                parsed_data = json.loads(match)
                                parsed_data = self._correct_common_errors(parsed_data)
                                return parsed_data
                            except:
                                try:
                                    parsed_data = json5.loads(match)
                                    parsed_data = self._correct_common_errors(parsed_data)
                                    return parsed_data
                                except:
                                    continue
                except:
                    pass

                # 所有方法都失败
                print(f"  ❌ JSON解析失败:")
                print(f"     标准JSON错误: {error1}")
                print(f"     json5错误: {error2}")
                print(f"     原始文本前200字符: {json_text[:200]}...")

                # 保存失败的JSON用于调试
                debug_path = Path(__file__).parent.parent / "output" / "debug"
                debug_path.mkdir(exist_ok=True)
                debug_file = debug_path / f"json_error_{int(time.time())}.txt"
                with open(debug_file, 'w', encoding='utf-8') as f:
                    f.write("原始JSON:\n")
                    f.write(json_text)
                    f.write("\n\n修复后JSON:\n")
                    f.write(fixed_json)
                    f.write(f"\n\n错误1: {error1}")
                    f.write(f"\n错误2: {error2}")

                return {}

    def _correct_common_errors(self, parsed_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        校正常见识别错误

        参数：
        parsed_data: 解析后的数据

        返回：
        校正后的数据
        """
        if not parsed_data or not isinstance(parsed_data, dict):
            return parsed_data

        result = parsed_data.copy()

        # 1. 统一字段：如果存在总成名称但零件名称为空，则将总成名称赋给零件名称
        if "总成名称" in result and result["总成名称"] and (not result.get("零件名称") or result["零件名称"] == ""):
            result["零件名称"] = result["总成名称"]

        # 2. 统一材料字段
        if "材料牌号" in result and result["材料牌号"] and (not result.get("主要材料") or result["主要材料"] == ""):
            result["主要材料"] = result["材料牌号"]

        # 3. 统一图号字段
        if "图号" in result and result["图号"] and (not result.get("零件图号") or result["零件图号"] == ""):
            result["零件图号"] = result["图号"]

        # 4. 使用语料库进行标准化
        if self.corpus_manager:
            result = self.corpus_manager.standardize_drawing_data(result)
        else:
            # 如果语料库不可用，使用原有的校正逻辑
            result = self._basic_correction(result)

        return result

    def _basic_correction(self, parsed_data: Dict[str, Any]) -> Dict[str, Any]:
        """基础校正（当语料库不可用时使用）"""
        result = parsed_data.copy()

        # 零件名称校正
        if "零件名称" in result:
            part_name = result["零件名称"]
            corrections = {
                "圆锯": "圆锥",
                "园锥": "圆锥",
                "園锥": "圆锥",
                "铀": "轴",
                "夾": "夹",
                "夾具体": "夹具体",
                "夾位体": "夹具体",
                "夹位体": "夹具体",
                "圆鋸": "圆锥",
                "鋸": "锯",
                "鋸齿": "锯齿"
            }
            for wrong, correct in corrections.items():
                if wrong in part_name:
                    part_name = part_name.replace(wrong, correct)
            result["零件名称"] = part_name

        # 总成名称校正
        if "总成名称" in result:
            assembly_name = result["总成名称"]
            corrections = {
                "圆锯": "圆锥",
                "园锥": "圆锥",
                "夾具": "夹具",
                "夾位": "夹位"
            }
            for wrong, correct in corrections.items():
                if wrong in assembly_name:
                    assembly_name = assembly_name.replace(wrong, correct)
            result["总成名称"] = assembly_name

        # 材料牌号校正
        material_fields = ["主要材料", "材料牌号"]
        for field in material_fields:
            if field in result and result[field]:
                material = result[field]
                material_corrections = {
                    "Ht200": "HT200",
                    "ht200": "HT200",
                    "Ht150": "HT150",
                    "ht150": "HT150",
                    "45#": "45钢",
                    "45號": "45钢",
                    "Q235A": "Q235",
                    "q235": "Q235",
                    "0235": "Q235",
                    "６２３５": "6235",
                    "８２３５": "8235"
                }
                for wrong, correct in material_corrections.items():
                    if wrong in material:
                        material = material.replace(wrong, correct)
                result[field] = material

        # 尺寸公差校正
        if "关键尺寸与公差" in result and isinstance(result["关键尺寸与公差"], list):
            for dim in result["关键尺寸与公差"]:
                if isinstance(dim, dict) and "数值" in dim:
                    value = dim["数值"]
                    # 修复全角符号
                    value = value.replace("φ", "φ")
                    value = value.replace("Φ", "φ")
                    value = value.replace("－", "-")
                    value = value.replace("＋", "+")
                    value = value.replace("～", "~")
                    dim["数值"] = value

        # 零件类型识别
        if "零件名称" in result:
            part_name = result["零件名称"].lower()
            if "轴" in part_name:
                result["_inferred_part_type"] = "shaft"
            elif "套" in part_name or "衬套" in part_name:
                result["_inferred_part_type"] = "bushing"
            elif "板" in part_name or "法兰" in part_name or "盖板" in part_name:
                result["_inferred_part_type"] = "plate"
            elif "座" in part_name or "支架" in part_name or "支撑" in part_name:
                result["_inferred_part_type"] = "bracket"
            elif "箱体" in part_name or "壳体" in part_name or "箱" in part_name:
                result["_inferred_part_type"] = "housing"
            elif "齿轮" in part_name or "蜗轮" in part_name:
                result["_inferred_part_type"] = "gear"
            elif "夹具" in part_name or "治具" in part_name:
                result["_inferred_part_type"] = "fixture"
            elif "装配" in part_name or "总成" in part_name or "组件" in part_name:
                result["_inferred_part_type"] = "assembly"
            elif "铸" in part_name or "铸造" in part_name:
                result["_inferred_part_type"] = "casting"
            else:
                result["_inferred_part_type"] = "general"

        return result

    def parse_to_json(self, image_path: str, prompt_type: str = "default",
                      max_retries: int = None, **kwargs) -> Dict[str, Any]:
        """
        解析图纸并返回结构化JSON数据

        参数：
        image_path: 图纸图片路径
        prompt_type: 提示词类型
        max_retries: 最大重试次数
        **kwargs: 其他API参数

        返回：
        解析结果字典
        """
        # 0. 参数检查和初始化
        if not os.path.exists(image_path):
            print(f"  ❌ 文件不存在: {image_path}")
            return {}

        max_retries = max_retries or MAX_RETRIES
        drawing_name = os.path.basename(image_path)

        print(f"  📄 开始解析: {drawing_name}")

        # 1. 获取提示词
        prompt = PROMPT_TEMPLATES.get(prompt_type, PROMPT_TEMPLATES["default"])

        # 2. 编码图片
        try:
            image_base64 = self._encode_image_to_base64(image_path)
        except Exception as e:
            print(f"  ❌ 图片编码失败: {e}")
            return {}

        # 3. 带并发控制和重试的API调用
        last_error = None
        rate_limit_hit = False

        for attempt in range(max_retries + 1):  # 包括首次尝试
            try:
                # 等待并获取信号量
                with self.semaphore:
                    # 等待请求间隔
                    self._wait_for_next_request()

                    # 如果是重试，计算退避延迟
                    if attempt > 0:
                        wait_time = self._calculate_retry_delay(attempt)
                        print(f"  ⏳ 第{attempt}次重试，等待{wait_time:.1f}秒...")
                        time.sleep(wait_time)

                    # 调用API
                    print(f"  🔄 调用API解析...")
                    api_result = self._call_glm_api(image_base64, prompt, **kwargs)

                    if not api_result["success"]:
                        last_error = api_result["error"]
                        rate_limit_hit = api_result.get("rate_limit", False)

                        # 如果是429错误，立即重试
                        if rate_limit_hit:
                            print(f"  ⚠ API频率限制: {last_error}")
                            continue
                        else:
                            print(f"  ❌ API调用失败: {last_error}")
                            continue

                    # 4. 清理和解析响应
                    raw_text = api_result["text"]
                    clean_json = self._clean_json_response(raw_text)

                    if not clean_json:
                        print(f"  ⚠ API返回内容为空或无效")
                        continue

                    # 5. 解析JSON
                    parsed_data = self._parse_json_with_fallback(clean_json)

                    if parsed_data:
                        # 添加元数据
                        parsed_data["_metadata"] = {
                            "source_file": drawing_name,
                            "prompt_type": prompt_type,
                            "model_used": self.model_name,
                            "parse_time": time.strftime("%Y-%m-%d %H:%M:%S")
                        }

                        # 打印识别结果摘要
                        self._print_parse_summary(parsed_data)

                        print(f"  ✅ 解析成功: {drawing_name}")
                        return parsed_data
                    else:
                        print(f"  ⚠ JSON解析失败，但API调用成功")

            except Exception as e:
                last_error = str(e)
                print(f"  ❌ 解析过程异常: {last_error}")

        # 所有尝试都失败
        print(f"  ❌ 所有{max_retries}次尝试都失败")
        if last_error:
            print(f"     最后错误: {last_error}")

        # 保存调试信息
        self._save_debug_info(image_path, prompt, last_error)
        return {}

    def _print_parse_summary(self, parsed_data: Dict[str, Any]):
        """打印解析结果摘要"""
        part_name = parsed_data.get("零件名称", parsed_data.get("总成名称", "未知"))
        material = parsed_data.get("主要材料", parsed_data.get("材料牌号", "未知"))
        part_type = parsed_data.get("_inferred_part_type", "未知")

        print(f"  📊 识别结果:")
        print(f"     名称: {part_name}")
        print(f"     材料: {material}")
        print(f"     类型: {part_type}")

        # 如果是装配图，显示部件数量
        if "部件列表" in parsed_data and isinstance(parsed_data["部件列表"], list):
            print(f"     部件数: {len(parsed_data['部件列表'])}")

        # 如果是零件图，显示特征数量
        if "加工特征" in parsed_data and isinstance(parsed_data["加工特征"], list):
            print(f"     特征数: {len(parsed_data['加工特征'])}")

    def _save_debug_info(self, image_path: str, prompt: str, error: str = None):
        """
        保存调试信息到文件

        参数：
        image_path: 图纸路径
        prompt: 使用的提示词
        error: 错误信息
        """
        from config import OUTPUT_DEBUG_FOLDER

        debug_file = OUTPUT_DEBUG_FOLDER / f"debug_{os.path.basename(image_path)}.txt"

        try:
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write("=" * 60 + "\n")
                f.write(f"调试信息 - {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("=" * 60 + "\n\n")

                f.write("图纸信息:\n")
                f.write(f"  文件: {image_path}\n")
                f.write(f"  大小: {os.path.getsize(image_path) / 1024:.1f} KB\n\n")

                f.write("提示词:\n")
                f.write(prompt[:500] + "...\n\n")

                if error:
                    f.write("错误信息:\n")
                    f.write(error + "\n\n")

                f.write("=" * 60 + "\n")
                f.write("调试信息结束\n")

            print(f"  💾 调试信息已保存: {debug_file}")
        except Exception as e:
            print(f"  ⚠ 保存调试信息失败: {e}")

    def parse_and_save(self, image_path: str, output_path: str = None, **kwargs) -> bool:
        """
        解析图纸并直接保存结果到JSON文件

        参数：
        image_path: 图纸路径
        output_path: 输出JSON文件路径
        **kwargs: 传递给parse_to_json的参数

        返回：
        成功返回True，失败返回False
        """
        from config import OUTPUT_RESULTS_FOLDER
        import json

        # 解析图纸
        result = self.parse_to_json(image_path, **kwargs)

        if not result:
            return False

        # 确定输出路径
        if output_path is None:
            filename = os.path.basename(image_path)
            name_without_ext = os.path.splitext(filename)[0]
            output_path = OUTPUT_RESULTS_FOLDER / f"{name_without_ext}_result.json"

        # 确保目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # 保存结果
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False, default=str)
            print(f"  💾 结果已保存: {output_path}")
            return True
        except Exception as e:
            print(f"  ❌ 保存结果失败: {e}")
            return False


# 使用示例
if __name__ == "__main__":
    # 测试代码
    parser = DrawingParser(max_concurrent=1)

    # 测试解析
    test_image = "input_drawings/test.jpg"
    if os.path.exists(test_image):
        result = parser.parse_to_json(test_image)
        if result:
            print("解析结果:", json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"测试图片不存在: {test_image}")
        print("请在input_drawings目录中放入测试图纸")