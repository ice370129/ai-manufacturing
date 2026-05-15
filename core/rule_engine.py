#!/usr/bin/env python3
"""
core/rule_engine.py - 工艺规则引擎模块 v0.4
功能：根据图纸特征和知识库规则，自动生成工艺卡片
改进：集成AI Ready语料库，优化工艺路线
核心类：RuleEngine - 工艺规则引擎
"""

import os
import json
import re
from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime

# 添加项目根目录到Python路径
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import (
    OUTPUT_PROCESS_CARDS_FOLDER,
    ENABLE_CORPUS_MANAGER
)

# 动态导入语料库管理器
try:
    from core.corpus_manager import CorpusManager

    CORPUS_MANAGER_AVAILABLE = True
except ImportError:
    CORPUS_MANAGER_AVAILABLE = False
    CorpusManager = None


class RuleEngine:
    """
    工艺规则引擎 - 核心类 v0.4

    功能：
    1. 分析图纸特征
    2. 匹配工艺规则
    3. 生成工艺卡片
    4. 优化工艺路线
    5. 集成语料库标准化
    """

    def __init__(self, knowledge_base=None):
        """
        初始化规则引擎

        参数：
        knowledge_base: 知识库实例，可选
        """
        self.knowledge_base = knowledge_base

        # 初始化语料库管理器
        self.corpus_manager = None
        if ENABLE_CORPUS_MANAGER and CORPUS_MANAGER_AVAILABLE:
            try:
                self.corpus_manager = CorpusManager()
            except Exception as e:
                print(f"  ⚠ 语料库管理器初始化失败: {e}")

        self.process_templates = self._load_process_templates()

        print(f"  ⚙️ 规则引擎初始化完成")
        print(f"     - 工艺模板数量: {len(self.process_templates)}")
        if knowledge_base:
            print(f"     - 知识库已连接")
        if self.corpus_manager:
            print(f"     - AI Ready语料库: 已集成")

    def _load_process_templates(self) -> Dict[str, Any]:
        """加载工艺模板"""
        templates = {
            "default": [
                {
                    "step_no": 10,
                    "name": "下料",
                    "content": "按图纸尺寸下料",
                    "equipment": "锯床/剪板机",
                    "parameters": {"下料方式": "锯切/剪切", "余量": "3-5mm"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 20,
                    "name": "粗加工",
                    "content": "粗加工各面，去除大部分余量",
                    "equipment": "铣床/车床",
                    "parameters": {"加工余量": "2-3mm"},
                    "time": "1-2小时"
                },
                {
                    "step_no": 30,
                    "name": "精加工",
                    "content": "精加工到尺寸，保证精度要求",
                    "equipment": "数控铣床/车床",
                    "parameters": {"精度": "IT7-IT8"},
                    "time": "2-3小时"
                },
                {
                    "step_no": 40,
                    "name": "钻孔/攻丝",
                    "content": "加工孔系和螺纹",
                    "equipment": "钻床/加工中心",
                    "parameters": {"孔精度": "H7-H8"},
                    "time": "1-2小时"
                },
                {
                    "step_no": 50,
                    "name": "去毛刺",
                    "content": "去除加工毛刺，倒角",
                    "equipment": "手工/振动研磨",
                    "parameters": {"倒角": "C0.5-C2"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 60,
                    "name": "清洗",
                    "content": "清洗零件，去除切屑和油污",
                    "equipment": "清洗机",
                    "parameters": {"清洗剂": "煤油/专用清洗液"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 70,
                    "name": "检验",
                    "content": "按图纸和工艺要求检验",
                    "equipment": "检测设备",
                    "parameters": {"检验依据": "图纸/工艺文件"},
                    "time": "1小时"
                }
            ],
            "hole_machining": [
                {
                    "step_no": 10,
                    "name": "中心钻定位",
                    "content": "用中心钻钻定位孔",
                    "equipment": "钻床/加工中心",
                    "parameters": {"钻头": "中心钻", "转速": "800-1200rpm"},
                    "time": "0.2小时"
                },
                {
                    "step_no": 20,
                    "name": "钻孔",
                    "content": "钻到所需直径，留精加工余量",
                    "equipment": "钻床/加工中心",
                    "parameters": {"钻头": "麻花钻", "转速": "300-800rpm"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 30,
                    "name": "扩孔/铰孔",
                    "content": "精加工孔到尺寸",
                    "equipment": "钻床/加工中心",
                    "parameters": {"刀具": "扩孔钻/铰刀", "精度": "H7-H8"},
                    "time": "0.3小时"
                },
                {
                    "step_no": 40,
                    "name": "倒角",
                    "content": "孔口倒角去毛刺",
                    "equipment": "钻床/加工中心",
                    "parameters": {"刀具": "倒角刀", "角度": "45°"},
                    "time": "0.1小时"
                }
            ],
            "shaft_machining": [
                {
                    "step_no": 10,
                    "name": "下料",
                    "content": "按图纸长度下料，留加工余量",
                    "equipment": "锯床",
                    "parameters": {"下料方式": "锯切", "余量": "5-10mm"},
                    "time": "0.3小时"
                },
                {
                    "step_no": 20,
                    "name": "车端面打中心孔",
                    "content": "车两端面，打中心孔",
                    "equipment": "车床",
                    "parameters": {"刀具": "端面车刀/中心钻"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 30,
                    "name": "粗车外圆",
                    "content": "粗车各外圆，留精车余量",
                    "equipment": "车床",
                    "parameters": {"余量": "2-3mm", "转速": "300-500rpm"},
                    "time": "1小时"
                },
                {
                    "step_no": 40,
                    "name": "精车外圆",
                    "content": "精车外圆到尺寸",
                    "equipment": "车床",
                    "parameters": {"精度": "IT6-IT7", "转速": "600-800rpm"},
                    "time": "1.5小时"
                },
                {
                    "step_no": 50,
                    "name": "车螺纹/沟槽",
                    "content": "车螺纹、退刀槽、倒角等",
                    "equipment": "车床",
                    "parameters": {"刀具": "螺纹车刀/切槽刀"},
                    "time": "0.8小时"
                },
                {
                    "step_no": 60,
                    "name": "铣键槽",
                    "content": "铣键槽到尺寸",
                    "equipment": "铣床",
                    "parameters": {"刀具": "键槽铣刀"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 70,
                    "name": "磨削外圆",
                    "content": "磨削重要外圆面，保证精度和粗糙度",
                    "equipment": "外圆磨床",
                    "parameters": {"精度": "IT5-IT6", "粗糙度": "Ra0.8"},
                    "time": "1.2小时"
                },
                {
                    "step_no": 80,
                    "name": "钻孔",
                    "content": "加工轴上的孔（如油孔、定位孔等）",
                    "equipment": "钻床/加工中心",
                    "parameters": {"钻头": "麻花钻"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 90,
                    "name": "去毛刺",
                    "content": "去除加工毛刺，倒角",
                    "equipment": "手工",
                    "parameters": {"倒角": "C1-C2"},
                    "time": "0.3小时"
                },
                {
                    "step_no": 100,
                    "name": "清洗",
                    "content": "清洗零件，去除切屑和油污",
                    "equipment": "清洗机",
                    "parameters": {"清洗剂": "煤油/专用清洗液"},
                    "time": "0.3小时"
                },
                {
                    "step_no": 110,
                    "name": "检验",
                    "content": "按图纸检验尺寸、形位公差",
                    "equipment": "检测设备",
                    "parameters": {"检验项目": "尺寸、跳动、粗糙度"},
                    "time": "0.5小时"
                }
            ],
            "casting_machining": [
                {
                    "step_no": 10,
                    "name": "铸造",
                    "content": "砂型铸造，获得铸件毛坯",
                    "equipment": "铸造生产线",
                    "parameters": {"铸造方法": "砂型铸造", "材料": "HT200/HT150"},
                    "time": "8小时"
                },
                {
                    "step_no": 20,
                    "name": "清砂处理",
                    "content": "去除铸件表面型砂、浇冒口、飞边",
                    "equipment": "抛丸机/清砂设备",
                    "parameters": {"清理方法": "抛丸/喷砂"},
                    "time": "2小时"
                },
                {
                    "step_no": 30,
                    "name": "热处理",
                    "content": "时效处理，消除铸造应力",
                    "equipment": "热处理炉",
                    "parameters": {"处理工艺": "自然时效/人工时效"},
                    "time": "24小时"
                },
                {
                    "step_no": 40,
                    "name": "粗加工",
                    "content": "粗加工各基准面，去除大部分余量",
                    "equipment": "铣床/镗床",
                    "parameters": {"加工余量": "3-5mm"},
                    "time": "3小时"
                },
                {
                    "step_no": 50,
                    "name": "时效处理",
                    "content": "二次时效，消除加工应力",
                    "equipment": "热处理炉",
                    "parameters": {"处理温度": "150-200℃", "时间": "6小时"},
                    "time": "8小时"
                },
                {
                    "step_no": 60,
                    "name": "精加工",
                    "content": "精加工到尺寸，保证精度要求",
                    "equipment": "数控铣床/加工中心",
                    "parameters": {"精度": "IT7-IT8"},
                    "time": "4小时"
                },
                {
                    "step_no": 70,
                    "name": "钻孔/攻丝",
                    "content": "加工孔系和螺纹",
                    "equipment": "钻床/加工中心",
                    "parameters": {"孔精度": "H7-H8"},
                    "time": "2小时"
                },
                {
                    "step_no": 80,
                    "name": "去毛刺",
                    "content": "去除加工毛刺，倒角",
                    "equipment": "手工/振动研磨",
                    "parameters": {"倒角": "C1-C3"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 90,
                    "name": "清洗",
                    "content": "高压清洗，去除切屑和油污",
                    "equipment": "高压清洗机",
                    "parameters": {"清洗压力": "5-10MPa"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 100,
                    "name": "喷漆/防锈",
                    "content": "表面喷漆或防锈处理",
                    "equipment": "喷漆设备",
                    "parameters": {"涂层": "防锈漆/面漆"},
                    "time": "2小时"
                },
                {
                    "step_no": 110,
                    "name": "检验",
                    "content": "按图纸和工艺要求全面检验",
                    "equipment": "检测设备",
                    "parameters": {"检验依据": "图纸/工艺文件"},
                    "time": "1小时"
                }
            ],
            "plate_machining": [
                {
                    "step_no": 10,
                    "name": "下料",
                    "content": "按图纸尺寸剪板或气割下料",
                    "equipment": "剪板机/火焰切割机",
                    "parameters": {"下料方式": "剪切/切割", "余量": "3-5mm"},
                    "time": "0.5小时"
                },
                {
                    "step_no": 20,
                    "name": "矫平",
                    "content": "矫平板材，保证平面度",
                    "equipment": "矫平机",
                    "parameters": {"平面度": "1-2mm/m"},
                    "time": "0.3小时"
                },
                {
                    "step_no": 30,
                    "name": "粗铣",
                    "content": "粗铣各面，去除氧化皮和余量",
                    "equipment": "铣床",
                    "parameters": {"加工余量": "2-3mm"},
                    "time": "1小时"
                },
                {
                    "step_no": 40,
                    "name": "精铣",
                    "content": "精铣到尺寸，保证平面度和垂直度",
                    "equipment": "数控铣床",
                    "parameters": {"精度": "IT7-IT8", "粗糙度": "Ra3.2"},
                    "time": "1.5小时"
                },
                {
                    "step_no": 50,
                    "name": "钻孔",
                    "content": "钻各孔，保证位置精度",
                    "equipment": "钻床/加工中心",
                    "parameters": {"孔精度": "H8-H9"},
                    "time": "1小时"
                },
                {
                    "step_no": 60,
                    "name": "攻丝",
                    "content": "攻螺纹孔",
                    "equipment": "攻丝机",
                    "parameters": {"螺纹精度": "6H-7H"},
                    "time": "0.5小时"
                }
            ]
        }

        return templates

    def analyze_drawing_features(self, drawing_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        分析图纸特征

        参数：
        drawing_data: 图纸解析数据

        返回：
        特征分析结果
        """
        part_name = drawing_data.get("零件名称", "")
        material = drawing_data.get("主要材料", drawing_data.get("材料牌号", ""))
        dimensions = drawing_data.get("关键尺寸与公差", [])
        requirements = drawing_data.get("技术条件与要求", [])
        features = drawing_data.get("加工特征", [])

        # 特征提取
        feature_analysis = {
            "holes": [],  # 孔特征
            "planes": [],  # 平面特征
            "shafts": [],  # 轴特征
            "threads": [],  # 螺纹特征
            "slots": [],  # 槽特征
            "special": [],  # 特殊特征
            "counters": {  # 特征计数
                "holes": 0,
                "planes": 0,
                "threads": 0,
                "slots": 0
            }
        }

        # 1. 分析关键尺寸
        for dim in dimensions:
            if not isinstance(dim, dict):
                continue

            content = dim.get("标注内容", "")
            value = dim.get("数值", "")
            tolerance = dim.get("公差", "")

            # 使用语料库标准化
            if self.corpus_manager:
                content = self.corpus_manager.standardize_feature(content)
                tolerance = self.corpus_manager.standardize_tolerance(tolerance)

            # 孔特征识别
            if "孔" in content or "φ" in str(value) or "Φ" in str(value) or "直径" in content:
                hole_info = {
                    "description": content,
                    "size": value,
                    "tolerance": tolerance,
                    "type": self._classify_hole_type(content, value)
                }
                feature_analysis["holes"].append(hole_info)
                feature_analysis["counters"]["holes"] += 1

            # 平面特征识别
            elif any(keyword in content for keyword in ["长", "宽", "高", "厚", "深", "距离", "尺寸"]):
                # 排除孔类尺寸
                if "孔" not in content and "φ" not in str(value) and "Φ" not in str(value):
                    plane_info = {
                        "description": content,
                        "size": value,
                        "tolerance": tolerance
                    }
                    feature_analysis["planes"].append(plane_info)
                    feature_analysis["counters"]["planes"] += 1

            # 螺纹特征识别
            elif "M" in str(value) or "螺纹" in content or "螺" in content:
                thread_info = {
                    "description": content,
                    "size": value,
                    "tolerance": tolerance
                }
                feature_analysis["threads"].append(thread_info)
                feature_analysis["counters"]["threads"] += 1

            # 槽特征识别
            elif "槽" in content or "键" in content or "沟" in content:
                slot_info = {
                    "description": content,
                    "size": value,
                    "tolerance": tolerance
                }
                feature_analysis["slots"].append(slot_info)
                feature_analysis["counters"]["slots"] += 1

        # 2. 分析加工特征
        for feature in features:
            if not isinstance(feature, dict):
                continue

            feature_type = feature.get("特征类型", "")
            if "孔" in feature_type:
                feature_analysis["counters"]["holes"] += 1
            elif "螺纹" in feature_type:
                feature_analysis["counters"]["threads"] += 1
            elif "槽" in feature_type:
                feature_analysis["counters"]["slots"] += 1

        # 3. 分析技术要求
        heat_treatment = []
        surface_treatment = []
        casting_requirements = []

        for req in requirements:
            if not isinstance(req, str):
                req = str(req)

            # 使用语料库标准化
            if self.corpus_manager:
                req = self.corpus_manager.standardize_process_term(req)

            req_text = req.lower()

            if any(keyword in req_text for keyword in ["热处理", "淬火", "回火", "退火", "调质", "正火"]):
                heat_treatment.append(req)

            if any(keyword in req_text for keyword in ["表面", "粗糙度", "ra", "镀", "涂", "氧化", "喷漆", "防锈"]):
                surface_treatment.append(req)

            if any(keyword in req_text for keyword in ["铸造", "铸件", "清砂", "时效", "浇注"]):
                casting_requirements.append(req)

        feature_analysis["special"].extend(heat_treatment)
        feature_analysis["special"].extend(surface_treatment)
        feature_analysis["special"].extend(casting_requirements)

        # 4. 零件类型识别
        inferred_type = drawing_data.get("_inferred_part_type", "")
        if not inferred_type:
            inferred_type = self._identify_part_type(part_name, feature_analysis)

        # 5. 毛坯类型识别
        blank_type = drawing_data.get("毛坯类型", "")
        if not blank_type:
            if "铸" in part_name or casting_requirements:
                blank_type = "铸件"
            elif "板" in part_name or feature_analysis["counters"]["planes"] > 2:
                blank_type = "板料"
            elif "轴" in part_name or feature_analysis.get("shafts"):
                blank_type = "棒料"
            else:
                blank_type = "型材"

        return {
            "part_name": part_name,
            "part_type": inferred_type,
            "blank_type": blank_type,
            "material": material,
            "features": feature_analysis,
            "summary": {
                "hole_count": feature_analysis["counters"]["holes"],
                "plane_count": feature_analysis["counters"]["planes"],
                "thread_count": feature_analysis["counters"]["threads"],
                "slot_count": feature_analysis["counters"]["slots"],
                "special_count": len(feature_analysis["special"]),
                "total_features": sum(feature_analysis["counters"].values())
            }
        }

    def _classify_hole_type(self, content: str, value: str) -> str:
        """分类孔类型"""
        content_lower = content.lower()
        value_str = str(value)

        if "螺纹" in content_lower or "M" in value_str:
            return "threaded_hole"
        elif "沉头" in content_lower or "沉孔" in content_lower or "锥" in content_lower:
            return "countersunk_hole"
        elif "通" in content_lower or "透" in content_lower:
            return "through_hole"
        elif "盲" in content_lower or "底" in content_lower:
            return "blind_hole"
        elif "定位" in content_lower or "销" in content_lower:
            return "positioning_hole"
        elif "油" in content_lower or "润滑" in content_lower:
            return "oil_hole"
        else:
            return "general_hole"

    def _identify_part_type(self, part_name: str, features: Dict[str, Any]) -> str:
        """识别零件类型"""
        name_lower = part_name.lower()

        # 基于名称的关键词识别
        if any(keyword in name_lower for keyword in ["轴", "销", "杆", "心轴", "辊"]):
            return "shaft"
        elif any(keyword in name_lower for keyword in ["套", "衬套", "轴承套", "套管"]):
            return "bushing"
        elif any(keyword in name_lower for keyword in ["板", "法兰", "盖板", "垫板", "模板"]):
            return "plate"
        elif any(keyword in name_lower for keyword in ["座", "支架", "支撑", "脚", "架"]):
            return "bracket"
        elif any(keyword in name_lower for keyword in ["箱体", "壳体", "箱", "柜", "盒"]):
            return "housing"
        elif any(keyword in name_lower for keyword in ["齿轮", "蜗轮", "齿", "轮"]):
            return "gear"
        elif any(keyword in name_lower for keyword in ["夹具", "治具", "胎具", "模"]):
            return "fixture"
        elif any(keyword in name_lower for keyword in ["装配", "总成", "组件", "机构", "装置"]):
            return "assembly"
        elif any(keyword in name_lower for keyword in ["铸", "浇", "砂"]):
            return "casting"
        else:
            # 基于特征识别
            if features["counters"]["holes"] > 5:
                return "plate_with_holes"
            elif features["counters"]["planes"] > 3:
                return "plate"
            else:
                return "general_part"

    def match_process_rules(self, feature_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        匹配工艺规则

        参数：
        feature_analysis: 特征分析结果

        返回：
        匹配的工艺规则
        """
        matched_rules = []
        part_type = feature_analysis.get("part_type", "")
        blank_type = feature_analysis.get("blank_type", "")
        features = feature_analysis.get("features", {})
        summary = feature_analysis.get("summary", {})

        # 使用语料库标准化
        if self.corpus_manager:
            part_type = self.corpus_manager.standardize_part_name(part_type)
            blank_type = self.corpus_manager.standardize_term(blank_type)

        # 1. 基于零件类型和毛坯类型的规则匹配
        if blank_type == "铸件" or part_type == "casting":
            matched_rules.append({
                "id": "casting_rule",
                "name": "铸件加工规则",
                "source": "builtin",
                "process_steps": self.process_templates.get("casting_machining", [])
            })
        elif part_type == "shaft":
            matched_rules.append({
                "id": "shaft_rule",
                "name": "轴类零件加工规则",
                "source": "builtin",
                "process_steps": self.process_templates.get("shaft_machining", [])
            })
        elif part_type in ["plate", "plate_with_holes", "bracket"]:
            matched_rules.append({
                "id": "plate_rule",
                "name": "板类零件加工规则",
                "source": "builtin",
                "process_steps": self.process_templates.get("plate_machining", [])
            })

        # 2. 基于特征的规则匹配
        # 孔加工规则
        if summary.get("hole_count", 0) > 0:
            matched_rules.append({
                "id": "hole_rule",
                "name": "孔加工规则",
                "source": "builtin",
                "process_steps": self.process_templates.get("hole_machining", [])
            })

        # 3. 从知识库查询规则
        if self.knowledge_base:
            try:
                kb_rules = self.knowledge_base.get_rules_by_feature(part_type)
                matched_rules.extend(kb_rules)
            except:
                pass

        # 4. 默认规则（如果没有匹配到特定规则）
        if not matched_rules:
            matched_rules.append({
                "id": "default_rule",
                "name": "默认加工规则",
                "source": "builtin",
                "process_steps": self.process_templates.get("default", [])
            })

        return matched_rules

    def generate_process_card(self, drawing_data: Dict[str, Any],
                              matched_rules: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        生成工艺卡片

        参数：
        drawing_data: 图纸解析数据
        matched_rules: 匹配的工艺规则

        返回：
        工艺卡片数据
        """
        # 基础信息
        part_name = drawing_data.get("零件名称", "未知零件")
        drawing_no = drawing_data.get("零件图号", drawing_data.get("图号", ""))
        material = drawing_data.get("主要材料", drawing_data.get("材料牌号", ""))

        # 使用语料库标准化
        if self.corpus_manager:
            part_name = self.corpus_manager.standardize_part_name(part_name)
            material = self.corpus_manager.standardize_material(material)

        # 特征分析
        feature_analysis = self.analyze_drawing_features(drawing_data)

        # 收集所有工艺步骤
        all_steps = []
        step_counter = 10  # 工序号起始值

        # 1. 从规则中提取步骤
        for rule in matched_rules:
            process_steps = rule.get("process_steps", [])

            for step in process_steps:
                # 复制步骤并分配工序号
                new_step = step.copy()
                new_step["step_no"] = step_counter
                new_step["rule_source"] = rule.get("id", "")

                # 使用语料库标准化
                if self.corpus_manager:
                    new_step["name"] = self.corpus_manager.standardize_process_term(new_step["name"])
                    new_step["equipment"] = self.corpus_manager.standardize_equipment(new_step["equipment"])

                all_steps.append(new_step)
                step_counter += 10

        # 2. 如果没有步骤，使用默认模板
        if not all_steps:
            default_steps = self.process_templates.get("default", [])
            for step in default_steps:
                all_steps.append(step.copy())

        # 3. 工艺路线优化（去重、排序、合并）
        optimized_steps = self._optimize_process_route(all_steps, feature_analysis)

        # 4. 估算总工时
        total_time_hours = self._estimate_total_time(optimized_steps)

        # 5. 构建工艺卡片
        process_card = {
            "工艺卡片信息": {
                "卡片编号": f"PC-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                "生成时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "生成方式": "规则引擎自动生成"
            },
            "零件信息": {
                "名称": part_name,
                "图号": drawing_no,
                "材料": material,
                "批量": 1,  # 默认批量
                "零件类型": feature_analysis.get("part_type", ""),
                "毛坯类型": feature_analysis.get("blank_type", "")
            },
            "特征分析": feature_analysis,
            "工艺路线": optimized_steps,
            "特殊要求": drawing_data.get("技术条件与要求", drawing_data.get("装配技术要求", [])),
            "工时统计": {
                "总工时": f"{total_time_hours:.1f}小时",
                "工序数量": len(optimized_steps)
            },
            "使用规则": [rule.get("id") for rule in matched_rules],
            "备注": "本工艺卡片由规则引擎自动生成，需工艺员审核确认。"
        }

        return process_card

    def _optimize_process_route(self, steps: List[Dict[str, Any]],
                                feature_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """优化工艺路线（去重、排序、合并）- 最终微调版"""
        if not steps:
            return []

        # 1. 基于零件类型的优化
        part_type = feature_analysis.get("part_type", "")
        blank_type = feature_analysis.get("blank_type", "")

        # 2. 去重：相同工序名称只保留一个
        seen_names = set()
        unique_steps = []

        for step in steps:
            step_name = step.get("name", "")
            if step_name and step_name not in seen_names:
                seen_names.add(step_name)
                unique_steps.append(step)

        # 3. 排序：按工艺逻辑排序
        # 定义工序优先级
        step_priority = {
            "下料": 1,
            "铸造": 2,
            "清砂处理": 3,
            "热处理": 4,
            "时效处理": 5,
            "粗加工": 6,
            "车端面打中心孔": 7,
            "粗车外圆": 8,
            "精车外圆": 9,
            "车螺纹/沟槽": 10,
            "精加工": 11,
            "磨削外圆": 12,
            "铣键槽": 13,
            "钻孔": 14,
            "中心钻定位": 15,
            "扩孔/铰孔": 16,
            "钻孔/攻丝": 17,
            "倒角": 18,
            "去毛刺": 19,
            "清洗": 20,
            "喷漆/防锈": 21,
            "检验": 22
        }

        # 按优先级排序
        unique_steps.sort(key=lambda x: step_priority.get(x.get("name", ""), 99))

        # 4. 铸件特殊处理
        if blank_type == "铸件" or part_type == "casting":
            # 铸件不需要重复的钻孔工序
            filtered_steps = []
            has_drilling_series = False

            for step in unique_steps:
                step_name = step.get("name", "")

                # 铸件不需要"下料"工序
                if step_name == "下料":
                    continue

                # 检查是否已经有钻孔系列
                if step_name in ["钻孔", "中心钻定位", "扩孔/铰孔", "倒角"]:
                    if not has_drilling_series:
                        filtered_steps.append(step)
                        if step_name == "钻孔":
                            has_drilling_series = True
                    continue

                filtered_steps.append(step)

            unique_steps = filtered_steps

        # 5. 轴类零件特殊处理
        if part_type == "shaft":
            # 确保下料在第一
            drilling_steps = []
            other_steps = []

            for step in unique_steps:
                step_name = step.get("name", "")
                if step_name in ["下料", "车端面打中心孔", "粗车外圆", "精车外圆",
                                 "车螺纹/沟槽", "铣键槽", "磨削外圆"]:
                    drilling_steps.append(step)
                else:
                    other_steps.append(step)

            # 重新组合：下料相关步骤 + 其他步骤
            unique_steps = drilling_steps + other_steps

        # 6. 重新编号（10, 20, 30...）
        for i, step in enumerate(unique_steps):
            step["step_no"] = (i + 1) * 10

        return unique_steps

    def _estimate_total_time(self, steps: List[Dict[str, Any]]) -> float:
        """估算总工时"""
        total_hours = 0.0

        for step in steps:
            time_str = step.get("time", "0")
            # 尝试从字符串中提取小时数
            if "小时" in time_str:
                try:
                    # 提取数字部分
                    # 处理范围值，如"4-8小时"取平均值
                    if "-" in time_str:
                        # 分割范围
                        parts = time_str.split("-")
                        if len(parts) >= 2:
                            # 提取两个数字
                            num1 = float(''.join(filter(lambda x: x.isdigit() or x == '.', parts[0])))
                            num2 = float(''.join(filter(lambda x: x.isdigit() or x == '.', parts[1])))
                            total_hours += (num1 + num2) / 2
                    else:
                        # 单个数值
                        num_str = ''.join(filter(lambda x: x.isdigit() or x == '.', time_str.split("小时")[0]))
                        if num_str:
                            total_hours += float(num_str)
                except:
                    pass
        return total_hours

    def save_process_card(self, process_card: Dict[str, Any],
                          output_path: str = None) -> str:
        """
        保存工艺卡片到文件

        参数：
        process_card: 工艺卡片数据
        output_path: 输出文件路径

        返回：
        保存的文件路径
        """
        if output_path is None:
            part_name = process_card["零件信息"]["名称"]
            # 清理文件名中的非法字符
            safe_name = re.sub(r'[<>:"/\\|?*]', '_', part_name)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = OUTPUT_PROCESS_CARDS_FOLDER / f"{safe_name}_工艺卡_{timestamp}.json"

        # 确保目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # 保存文件
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(process_card, f, indent=2, ensure_ascii=False, default=str)
            print(f"  💾 工艺卡片已保存: {output_path}")
            return str(output_path)
        except Exception as e:
            print(f"  ❌ 保存工艺卡片失败: {e}")
            return ""


# 使用示例
if __name__ == "__main__":
    # 测试规则引擎
    engine = RuleEngine()

    # 测试数据
    test_drawing_data = {
        "零件名称": "测试轴",
        "零件图号": "ZS-001",
        "主要材料": "45钢",
        "关键尺寸与公差": [
            {"标注内容": "轴径", "数值": "φ30", "公差": "±0.01"},
            {"标注内容": "长度", "数值": "100", "公差": "±0.1"},
            {"标注内容": "键槽宽", "数值": "8", "公差": "±0.02"}
        ],
        "技术条件与要求": [
            "调质处理HB220-250",
            "未注倒角C1"
        ]
    }

    # 特征分析
    features = engine.analyze_drawing_features(test_drawing_data)
    print("特征分析:", json.dumps(features, indent=2, ensure_ascii=False))

    # 匹配规则
    rules = engine.match_process_rules(features)
    print(f"\n匹配规则数量: {len(rules)}")

    # 生成工艺卡片
    process_card = engine.generate_process_card(test_drawing_data, rules)
    print(f"\n工艺卡片生成成功，包含 {len(process_card['工艺路线'])} 个工序")