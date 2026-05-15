#!/usr/bin/env python3
"""
core/knowledge_base.py - 知识库模块 v0.4
功能：管理工艺规则和历史案例，支持AI Ready语料库
改进：集成语料库标准化，修复重复案例保存
核心类：KnowledgeBase - 知识库管理器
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
    KNOWLEDGE_BASE_DIR,
    HISTORICAL_CASES_FILE,
    RULES_FILE,
    ENABLE_CORPUS_MANAGER
)

# 动态导入语料库管理器
try:
    from core.corpus_manager import CorpusManager

    CORPUS_MANAGER_AVAILABLE = True
except ImportError:
    CORPUS_MANAGER_AVAILABLE = False
    CorpusManager = None


class KnowledgeBase:
    """
    知识库管理器 - 核心类 v0.4

    功能：
    1. 管理工艺规则（加载、查询、更新）
    2. 管理历史解析案例（存储、检索相似案例）
    3. 集成AI Ready语料库进行标准化
    4. 提供基于规则和案例的工艺建议
    """

    def __init__(self, kb_dir: str = None):
        """
        初始化知识库

        参数：
        kb_dir: 知识库目录路径
        """
        # 设置知识库目录
        self.kb_dir = Path(kb_dir) if kb_dir else KNOWLEDGE_BASE_DIR

        # 确保目录存在
        self.kb_dir.mkdir(parents=True, exist_ok=True)

        # 文件路径
        self.rules_file = self.kb_dir / "rules.json"
        self.cases_file = self.kb_dir / "historical_cases.json"

        # 初始化语料库管理器
        self.corpus_manager = None
        if ENABLE_CORPUS_MANAGER and CORPUS_MANAGER_AVAILABLE:
            try:
                self.corpus_manager = CorpusManager()
            except Exception as e:
                print(f"  ⚠ 语料库管理器初始化失败: {e}")

        # 加载数据
        self.rules = self._load_rules()
        self.cases = self._load_cases()

        # 打印初始化信息
        print(f"  🧠 知识库初始化完成")
        print(f"     - 目录: {self.kb_dir}")
        print(f"     - 规则数量: {len(self.rules)}")
        print(f"     - 历史案例: {len(self.cases)}")
        if self.corpus_manager:
            print(f"     - AI Ready语料库: 已集成")

    def _load_rules(self) -> List[Dict[str, Any]]:
        """
        加载工艺规则

        规则格式：
        {
            "id": "规则ID",
            "name": "规则名称",
            "description": "规则描述",
            "condition": {
                "零件类型": ["轴", "套", "板"],
                "材料": ["45钢", "Q235", "HT200"],
                "特征": ["孔", "螺纹", "平面"]
            },
            "actions": [
                {
                    "type": "process_step",
                    "name": "工序名称",
                    "parameters": {
                        "设备": "设备类型",
                        "刀具": "刀具类型",
                        "参数": "加工参数"
                    }
                }
            ],
            "priority": 1
        }
        """
        if not self.rules_file.exists():
            # 创建默认规则
            default_rules = self._create_default_rules()
            self._save_rules(default_rules)
            return default_rules

        try:
            with open(self.rules_file, 'r', encoding='utf-8') as f:
                rules = json.load(f)
                if not isinstance(rules, list):
                    print(f"  ⚠ 规则文件格式错误，使用默认规则")
                    return self._create_default_rules()

                # 使用语料库标准化规则
                if self.corpus_manager:
                    rules = self._standardize_rules(rules)

                return rules
        except Exception as e:
            print(f"  ⚠ 加载规则文件失败: {e}")
            return self._create_default_rules()

    def _standardize_rules(self, rules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """使用语料库标准化规则"""
        if not self.corpus_manager or not rules:
            return rules

        standardized_rules = []

        for rule in rules:
            standardized_rule = rule.copy()

            # 标准化规则名称
            if "name" in standardized_rule and standardized_rule["name"]:
                standardized_rule["name"] = self.corpus_manager.standardize_process_term(
                    standardized_rule["name"]
                )

            # 标准化条件
            if "condition" in standardized_rule and isinstance(standardized_rule["condition"], dict):
                for key, value in standardized_rule["condition"].items():
                    if isinstance(value, list):
                        # 标准化列表中的每个术语
                        standardized_values = []
                        for term in value:
                            if key == "零件类型":
                                standardized_values.append(self.corpus_manager.standardize_part_name(term))
                            elif key == "材料":
                                standardized_values.append(self.corpus_manager.standardize_material(term))
                            elif key == "特征":
                                standardized_values.append(self.corpus_manager.standardize_feature(term))
                            elif key == "设备":
                                standardized_values.append(self.corpus_manager.standardize_equipment(term))
                            else:
                                standardized_values.append(term)
                        standardized_rule["condition"][key] = standardized_values

            # 标准化动作
            if "actions" in standardized_rule and isinstance(standardized_rule["actions"], list):
                for action in standardized_rule["actions"]:
                    if isinstance(action, dict):
                        # 标准化工序名称
                        if "name" in action and action["name"]:
                            action["name"] = self.corpus_manager.standardize_process_term(action["name"])

                        # 标准化参数
                        if "parameters" in action and isinstance(action["parameters"], dict):
                            for param_key, param_value in action["parameters"].items():
                                if param_key in ["设备", "刀具"] and isinstance(param_value, str):
                                    action["parameters"][param_key] = self.corpus_manager.standardize_equipment(
                                        param_value)

            standardized_rules.append(standardized_rule)

        return standardized_rules

    def _create_default_rules(self) -> List[Dict[str, Any]]:
        """创建默认工艺规则（当没有规则文件时）"""
        default_rules = [
            {
                "id": "rule_001",
                "name": "孔加工规则",
                "description": "适用于各种孔的加工",
                "condition": {
                    "特征": ["孔", "螺纹孔", "沉头孔", "通孔", "盲孔"]
                },
                "actions": [
                    {
                        "type": "process_step",
                        "name": "钻孔",
                        "parameters": {
                            "设备": "钻床/加工中心",
                            "刀具": "麻花钻",
                            "参数": "根据孔径和材料选择转速和进给"
                        }
                    },
                    {
                        "type": "process_step",
                        "name": "倒角",
                        "parameters": {
                            "设备": "钻床/加工中心",
                            "刀具": "倒角刀",
                            "参数": "45°倒角，深度0.5-2mm"
                        }
                    }
                ],
                "priority": 1
            },
            {
                "id": "rule_002",
                "name": "平面铣削规则",
                "description": "适用于平面和槽的加工",
                "condition": {
                    "特征": ["平面", "槽", "台阶", "凹坑"]
                },
                "actions": [
                    {
                        "type": "process_step",
                        "name": "粗铣",
                        "parameters": {
                            "设备": "铣床/加工中心",
                            "刀具": "面铣刀/立铣刀",
                            "参数": "大切深，大进给，去除余量"
                        }
                    },
                    {
                        "type": "process_step",
                        "name": "精铣",
                        "parameters": {
                            "设备": "铣床/加工中心",
                            "刀具": "精铣刀",
                            "参数": "小切深，小进给，保证尺寸和表面质量"
                        }
                    }
                ],
                "priority": 2
            },
            {
                "id": "rule_003",
                "name": "轴类零件规则",
                "description": "适用于轴、销、杆类零件",
                "condition": {
                    "零件类型": ["轴", "销", "杆", "心轴"]
                },
                "actions": [
                    {
                        "type": "process_step",
                        "name": "车削外圆",
                        "parameters": {
                            "设备": "车床",
                            "刀具": "外圆车刀",
                            "参数": "根据直径和长度选择切削参数"
                        }
                    },
                    {
                        "type": "process_step",
                        "name": "磨削外圆",
                        "parameters": {
                            "设备": "外圆磨床",
                            "刀具": "砂轮",
                            "参数": "保证尺寸精度和表面粗糙度"
                        }
                    }
                ],
                "priority": 1
            },
            {
                "id": "rule_004",
                "name": "铸件加工规则",
                "description": "适用于铸造毛坯的加工",
                "condition": {
                    "毛坯类型": ["铸件"],
                    "零件类型": ["铸件", "箱体", "壳体"]
                },
                "actions": [
                    {
                        "type": "process_step",
                        "name": "清砂处理",
                        "parameters": {
                            "设备": "抛丸机/清砂设备",
                            "参数": "去除铸件表面型砂、浇冒口、飞边"
                        }
                    },
                    {
                        "type": "process_step",
                        "name": "时效处理",
                        "parameters": {
                            "设备": "热处理炉",
                            "参数": "消除铸造应力"
                        }
                    }
                ],
                "priority": 2
            },
            {
                "id": "rule_005",
                "name": "板类零件规则",
                "description": "适用于板、法兰、盖板类零件",
                "condition": {
                    "零件类型": ["板", "法兰", "盖板", "垫板"]
                },
                "actions": [
                    {
                        "type": "process_step",
                        "name": "下料",
                        "parameters": {
                            "设备": "剪板机/火焰切割机",
                            "参数": "按图纸尺寸剪板或气割下料"
                        }
                    },
                    {
                        "type": "process_step",
                        "name": "矫平",
                        "parameters": {
                            "设备": "矫平机",
                            "参数": "矫平板材，保证平面度"
                        }
                    }
                ],
                "priority": 2
            }
        ]

        return default_rules

    def _save_rules(self, rules: List[Dict[str, Any]]) -> bool:
        """保存规则到文件"""
        try:
            with open(self.rules_file, 'w', encoding='utf-8') as f:
                json.dump(rules, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"  ❌ 保存规则失败: {e}")
            return False

    def _load_cases(self) -> List[Dict[str, Any]]:
        """加载历史案例"""
        if not self.cases_file.exists():
            return []

        try:
            with open(self.cases_file, 'r', encoding='utf-8') as f:
                cases = json.load(f)
                if not isinstance(cases, list):
                    return []

                # 使用语料库标准化案例
                if self.corpus_manager:
                    cases = self._standardize_cases(cases)

                return cases
        except Exception as e:
            print(f"  ⚠ 加载案例文件失败: {e}")
            return []

    def _standardize_cases(self, cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """使用语料库标准化历史案例"""
        if not self.corpus_manager or not cases:
            return cases

        standardized_cases = []

        for case in cases:
            standardized_case = case.copy()

            # 标准化零件信息
            if "零件名称" in standardized_case and standardized_case["零件名称"]:
                standardized_case["零件名称"] = self.corpus_manager.standardize_part_name(
                    standardized_case["零件名称"]
                )

            if "主要材料" in standardized_case and standardized_case["主要材料"]:
                standardized_case["主要材料"] = self.corpus_manager.standardize_material(
                    standardized_case["主要材料"]
                )

            # 标准化工艺卡片
            if "工艺卡片" in standardized_case and isinstance(standardized_case["工艺卡片"], dict):
                # 标准化零件信息
                if "零件信息" in standardized_case["工艺卡片"]:
                    part_info = standardized_case["工艺卡片"]["零件信息"]
                    if "名称" in part_info and part_info["名称"]:
                        part_info["名称"] = self.corpus_manager.standardize_part_name(part_info["名称"])
                    if "材料" in part_info and part_info["材料"]:
                        part_info["材料"] = self.corpus_manager.standardize_material(part_info["材料"])
                    if "零件类型" in part_info and part_info["零件类型"]:
                        part_info["零件类型"] = self.corpus_manager.standardize_part_name(part_info["零件类型"])

                # 标准化工艺路线
                if "工艺路线" in standardized_case["工艺卡片"] and isinstance(standardized_case["工艺卡片"]["工艺路线"],
                                                                              list):
                    for step in standardized_case["工艺卡片"]["工艺路线"]:
                        if "name" in step and step["name"]:
                            step["name"] = self.corpus_manager.standardize_process_term(step["name"])
                        if "equipment" in step and step["equipment"]:
                            step["equipment"] = self.corpus_manager.standardize_equipment(step["equipment"])

            standardized_cases.append(standardized_case)

        return standardized_cases

    def _save_cases(self) -> bool:
        """保存案例到文件"""
        try:
            with open(self.cases_file, 'w', encoding='utf-8') as f:
                json.dump(self.cases, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"  ❌ 保存案例失败: {e}")
            return False

    def get_rules_by_feature(self, feature_type: str, material: str = None) -> List[Dict[str, Any]]:
        """
        根据特征类型查询工艺规则

        参数：
        feature_type: 特征类型
        material: 材料类型，可选

        返回：
        匹配的规则列表
        """
        # 使用语料库标准化输入
        if self.corpus_manager:
            feature_type = self.corpus_manager.standardize_feature(feature_type)
            if material:
                material = self.corpus_manager.standardize_material(material)

        matched_rules = []

        for rule in self.rules:
            conditions = rule.get("condition", {})

            # 检查特征条件
            feature_conditions = conditions.get("特征", [])
            part_type_conditions = conditions.get("零件类型", [])

            # 特征匹配
            feature_match = feature_type in feature_conditions if feature_conditions else False

            # 零件类型匹配
            part_type_match = feature_type in part_type_conditions if part_type_conditions else False

            # 材料匹配
            material_match = True
            if material:
                material_conditions = conditions.get("材料", [])
                if material_conditions:
                    material_match = material in material_conditions

            if (feature_match or part_type_match) and material_match:
                matched_rules.append(rule)

        # 按优先级排序
        matched_rules.sort(key=lambda x: x.get("priority", 99))
        return matched_rules

    def get_similar_cases(self, part_name: str, material: str = None,
                          max_results: int = 5) -> List[Dict[str, Any]]:
        """
        查询相似历史案例

        参数：
        part_name: 零件名称
        material: 材料类型，可选
        max_results: 最大返回结果数

        返回：
        相似案例列表，按相似度排序
        """
        if not self.cases:
            return []

        # 使用语料库标准化输入
        if self.corpus_manager:
            part_name = self.corpus_manager.standardize_part_name(part_name)
            if material:
                material = self.corpus_manager.standardize_material(material)

        scored_cases = []

        for case in self.cases:
            score = 0

            # 1. 名称相似度
            case_name = case.get("零件名称", "").lower()
            query_name = part_name.lower()

            # 完全匹配
            if case_name == query_name:
                score += 5
            # 部分匹配
            elif query_name in case_name or case_name in query_name:
                score += 3
            # 同义词匹配
            elif self.corpus_manager and self.corpus_manager.is_synonym(case_name, query_name):
                score += 4
            # 关键词匹配
            elif any(keyword in case_name for keyword in ["轴", "套", "板", "座", "架"]):
                if any(keyword in query_name for keyword in ["轴", "套", "板", "座", "架"]):
                    score += 1

            # 2. 材料匹配
            if material and material in case.get("主要材料", ""):
                score += 2

            if score > 0:
                scored_cases.append({
                    "case": case,
                    "score": score
                })

        # 按分数排序
        scored_cases.sort(key=lambda x: x["score"], reverse=True)

        # 返回指定数量的结果
        return [item["case"] for item in scored_cases[:max_results]]

    def add_case(self, drawing_data: Dict[str, Any], process_card: Dict[str, Any]) -> str:
        """
        添加新的历史案例

        参数：
        drawing_data: 图纸解析数据
        process_card: 工艺卡片数据

        返回：
        案例ID，如果已存在则返回空字符串
        """
        # 获取零件信息
        part_name = drawing_data.get("零件名称", drawing_data.get("总成名称", ""))
        drawing_no = drawing_data.get("零件图号", drawing_data.get("图号", ""))
        material = drawing_data.get("主要材料", drawing_data.get("材料牌号", ""))

        # 使用语料库标准化
        if self.corpus_manager:
            part_name = self.corpus_manager.standardize_part_name(part_name)
            material = self.corpus_manager.standardize_material(material)

        # 如果零件名称为空，不保存
        if not part_name or part_name.strip() == "":
            print(f"  ⚠ 零件名称为空，不保存案例")
            return ""

        # 查找是否已存在相同案例
        for case in self.cases:
            existing_name = case.get("零件名称", "")
            existing_no = case.get("零件图号", "")
            existing_material = case.get("主要材料", "")

            # 比较逻辑
            if existing_name == part_name:
                # 如果图号也相同，则认为是相同案例
                if existing_no == drawing_no or (not existing_no and not drawing_no):
                    print(f"  ⚠ 案例已存在: {part_name}")
                    return ""

        # 生成新案例ID
        case_id = f"case_{len(self.cases) + 1:04d}"

        # 创建案例
        new_case = {
            "id": case_id,
            "零件名称": part_name,
            "零件图号": drawing_no,
            "主要材料": material,
            "添加时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "图纸数据": drawing_data,
            "工艺卡片": process_card
        }

        # 添加到案例列表
        self.cases.append(new_case)

        # 保存到文件
        if self._save_cases():
            print(f"  💾 历史案例已保存: {case_id}")
            return case_id
        else:
            print(f"  ⚠ 历史案例保存失败: {case_id}")
            return ""

    def get_knowledge_summary(self, drawing_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取知识摘要，为工艺生成提供参考

        参数：
        drawing_data: 图纸解析数据

        返回：
        知识摘要
        """
        part_name = drawing_data.get("零件名称", "")
        material = drawing_data.get("主要材料", "")

        # 使用语料库标准化
        if self.corpus_manager:
            part_name = self.corpus_manager.standardize_part_name(part_name)
            material = self.corpus_manager.standardize_material(material)

        # 提取特征
        features = self._extract_features(drawing_data)

        # 查询规则
        matched_rules = []
        for feature in features:
            rules = self.get_rules_by_feature(feature, material)
            matched_rules.extend(rules)

        # 去重
        seen_rule_ids = set()
        unique_rules = []
        for rule in matched_rules:
            if rule["id"] not in seen_rule_ids:
                seen_rule_ids.add(rule["id"])
                unique_rules.append(rule)

        # 查询相似案例
        similar_cases = self.get_similar_cases(part_name, material, max_results=3)

        return {
            "零件信息": {
                "名称": part_name,
                "材料": material,
                "特征": features
            },
            "匹配规则": unique_rules,
            "相似案例": similar_cases,
            "摘要": f"找到 {len(unique_rules)} 条相关规则，{len(similar_cases)} 个相似案例"
        }

    def _extract_features(self, drawing_data: Dict[str, Any]) -> List[str]:
        """从图纸数据中提取加工特征"""
        features = set()

        # 1. 从关键尺寸中提取
        for dim in drawing_data.get("关键尺寸与公差", []):
            content = dim.get("标注内容", "")
            value = dim.get("数值", "")

            # 使用语料库标准化
            if self.corpus_manager:
                content = self.corpus_manager.standardize_feature(content)

            # 孔特征
            if "孔" in content or "φ" in str(value):
                features.add("孔")

            # 平面特征
            if any(keyword in content for keyword in ["长", "宽", "高", "厚", "深"]):
                features.add("平面")

            # 槽特征
            if "槽" in content:
                features.add("槽")

            # 螺纹特征
            if "M" in str(value) or "螺纹" in content:
                features.add("螺纹")

        # 2. 从技术要求中提取
        for req in drawing_data.get("技术条件与要求", []):
            req_text = str(req).lower()

            if any(keyword in req_text for keyword in ["热处理", "淬火", "回火", "退火"]):
                features.add("热处理")

            if any(keyword in req_text for keyword in ["表面", "粗糙度", "ra", "镀"]):
                features.add("表面处理")

        return list(features)

    def update_rule(self, rule_id: str, rule_data: Dict[str, Any]) -> bool:
        """
        更新规则

        参数：
        rule_id: 规则ID
        rule_data: 规则数据

        返回：
        成功返回True，失败返回False
        """
        for i, rule in enumerate(self.rules):
            if rule.get("id") == rule_id:
                self.rules[i] = rule_data
                return self._save_rules(self.rules)

        # 如果规则不存在，添加新规则
        self.rules.append(rule_data)
        return self._save_rules(self.rules)

    def search_cases_by_keyword(self, keyword: str, field: str = "all") -> List[Dict[str, Any]]:
        """
        根据关键词搜索案例

        参数：
        keyword: 搜索关键词
        field: 搜索字段（all/name/material/type）

        返回：
        匹配的案例列表
        """
        if not keyword or not self.cases:
            return []

        keyword_lower = keyword.lower()
        matched_cases = []

        for case in self.cases:
            matched = False

            if field in ["all", "name"]:
                case_name = case.get("零件名称", "").lower()
                if keyword_lower in case_name:
                    matched = True

            if not matched and field in ["all", "material"]:
                case_material = case.get("主要材料", "").lower()
                if keyword_lower in case_material:
                    matched = True

            if not matched and field in ["all", "type"]:
                process_card = case.get("工艺卡片", {})
                if isinstance(process_card, dict):
                    part_info = process_card.get("零件信息", {})
                    if isinstance(part_info, dict):
                        part_type = part_info.get("零件类型", "").lower()
                        if keyword_lower in part_type:
                            matched = True

            if matched:
                matched_cases.append(case)

        return matched_cases

    def export_cases_to_file(self, output_path: str = None) -> bool:
        """
        导出所有案例到文件

        参数：
        output_path: 输出文件路径

        返回：
        成功返回True
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.kb_dir / f"cases_export_{timestamp}.json"

        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(self.cases, f, indent=2, ensure_ascii=False)
            print(f"  💾 案例已导出: {output_path}")
            return True
        except Exception as e:
            print(f"  ❌ 导出案例失败: {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """获取知识库统计信息"""
        # 按零件类型统计
        part_type_stats = {}
        material_stats = {}

        for case in self.cases:
            process_card = case.get("工艺卡片", {})
            if isinstance(process_card, dict):
                part_info = process_card.get("零件信息", {})
                if isinstance(part_info, dict):
                    part_type = part_info.get("零件类型", "未知")
                    material = part_info.get("材料", "未知")

                    part_type_stats[part_type] = part_type_stats.get(part_type, 0) + 1
                    material_stats[material] = material_stats.get(material, 0) + 1

        return {
            "total_cases": len(self.cases),
            "total_rules": len(self.rules),
            "part_type_distribution": part_type_stats,
            "material_distribution": material_stats,
            "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }


# 使用示例
if __name__ == "__main__":
    # 测试知识库
    kb = KnowledgeBase()

    # 测试查询规则
    rules = kb.get_rules_by_feature("孔")
    print(f"孔加工规则数量: {len(rules)}")

    # 测试相似案例查询
    similar = kb.get_similar_cases("轴承座", "HT200")
    print(f"相似案例数量: {len(similar)}")

    # 获取统计信息
    stats = kb.get_statistics()
    print(f"\n知识库统计:")
    print(f"  案例总数: {stats['total_cases']}")
    print(f"  规则总数: {stats['total_rules']}")
    print(f"  零件类型分布: {stats['part_type_distribution']}")