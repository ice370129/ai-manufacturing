#!/usr/bin/env python3
"""
core/corpus_manager.py - AI Ready语料库管理器 v0.4.3
功能：管理标准术语库，实现术语标准化
修复：添加缺失的 fuzzy_match 方法
核心类：CorpusManager - 语料库管理器
"""

import json
import re
import os
from typing import Dict, Any, List, Optional, Set, Tuple
from pathlib import Path
import sys

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import (
    DATA_DIR,
    CORPUS_DIR,
    AI_READY_CORPUS_PATH
)


class CorpusManager:
    """
    AI Ready语料库管理器 - 核心类 v0.4.3

    功能：
    1. 加载标准术语库
    2. 术语标准化（别名→标准名）
    3. 多级术语匹配
    4. 支持模糊匹配
    5. 增强JSON容错
    """

    def __init__(self, corpus_path: str = None):
        """
        初始化语料库管理器

        参数：
        corpus_path: 语料库文件路径，如为None则使用config中的配置
        """
        self.corpus_path = Path(corpus_path) if corpus_path else AI_READY_CORPUS_PATH

        # 默认语料库结构（如果竞赛未提供）
        self.default_corpus = {
            "part_names": {
                "圆锥齿轮": ["圆锥齿轮", "锥齿轮", "锥形齿轮", "bevel gear", "conical gear"],
                "轴": ["轴", "心轴", "主轴", "传动轴", "shaft", "spindle"],
                "夹具体": ["夹具体", "夹具主体", "夹具底座", "fixture body"],
                "轴承座": ["轴承座", "轴承架", "轴承支撑", "bearing seat"],
                "法兰": ["法兰", "法兰盘", "凸缘", "flange"],
                "盖板": ["盖板", "端盖", "封板", "cover plate"],
                "衬套": ["衬套", "轴套", "套筒", "bushing", "sleeve"],
                "键": ["键", "平键", "花键", "楔键", "key"],
                "销": ["销", "定位销", "圆柱销", "圆锥销", "pin"],
                "螺栓": ["螺栓", "螺钉", "螺杆", "bolt", "screw"],
                "螺母": ["螺母", "螺帽", "nut"],
                "垫圈": ["垫圈", "垫片", "washer", "spacer"],
                "轴系": ["轴系", "轴组件", "轴系总成", "shaft assembly"],
                "夹具": ["夹具", "治具", "夹持装置", "fixture", "jig"],
                "齿轮箱": ["齿轮箱", "变速箱", "齿轮传动箱", "gear box"],
                "箱体": ["箱体", "壳体", "机箱", "机壳", "box", "housing"],
                "支架": ["支架", "支撑架", "固定架", "bracket", "support"],
                "联轴器": ["联轴器", "联轴节", "耦合器", "coupling"],
                "带轮": ["带轮", "皮带轮", "槽轮", "pulley"],
                "蜗轮": ["蜗轮", "蜗杆", "蜗轮蜗杆", "worm gear"]
            },
            "materials": {
                "HT200": ["HT200", "灰铸铁200", "灰铁200", "灰口铸铁200"],
                "HT150": ["HT150", "灰铸铁150", "灰铁150", "灰口铸铁150"],
                "HT250": ["HT250", "灰铸铁250", "灰铁250", "灰口铸铁250"],
                "QT400": ["QT400", "球墨铸铁400", "球铁400", "球墨铸铁QT400"],
                "QT450": ["QT450", "球墨铸铁450", "球铁450", "球墨铸铁QT450"],
                "45钢": ["45钢", "45#", "45号钢", "45号", "45 steel", "S45C"],
                "Q235": ["Q235", "Q235A", "Q235B", "普通碳素钢", "carbon steel"],
                "Q345": ["Q345", "Q345A", "Q345B", "低合金高强度钢"],
                "40Cr": ["40Cr", "40铬", "合金结构钢", "40Cr steel"],
                "20CrMnTi": ["20CrMnTi", "20铬锰钛", "渗碳钢", "case hardening steel"],
                "65Mn": ["65Mn", "65锰", "弹簧钢", "spring steel"],
                "GCr15": ["GCr15", "GCr15轴承钢", "高碳铬轴承钢", "bearing steel"],
                "G235": ["G235", "轴承钢", "G235轴承钢"],
                "T8A": ["T8A", "T8工具钢", "碳素工具钢"],
                "T10A": ["T10A", "T10工具钢", "碳素工具钢"],
                "Cr12": ["Cr12", "Cr12模具钢", "冷作模具钢"],
                "Cr12MoV": ["Cr12MoV", "Cr12MoV模具钢", "冷作模具钢"],
                "3Cr2W8V": ["3Cr2W8V", "3Cr2W8V模具钢", "热作模具钢"],
                "H13": ["H13", "H13模具钢", "热作模具钢", "4Cr5MoSiV1"],
                "P20": ["P20", "P20模具钢", "塑料模具钢", "3Cr2Mo"],
                "718": ["718", "718模具钢", "塑料模具钢"],
                "S136": ["S136", "S136模具钢", "不锈钢模具钢"],
                "304": ["304", "304不锈钢", "奥氏体不锈钢", "0Cr18Ni9"],
                "316": ["316", "316不锈钢", "奥氏体不锈钢", "0Cr17Ni12Mo2"],
                "420": ["420", "420不锈钢", "马氏体不锈钢", "3Cr13"],
                "6061": ["6061", "6061铝合金", "铝镁硅合金"],
                "7075": ["7075", "7075铝合金", "铝锌镁铜合金"],
                "H62": ["H62", "H62黄铜", "铜锌合金"],
                "ZCuSn10Zn2": ["ZCuSn10Zn2", "锡青铜10-2", "铸造锡青铜"],
                "ZCuAl10Fe3": ["ZCuAl10Fe3", "铝青铜10-3", "铸造铝青铜"]
            },
            "process_terms": {
                "车削": ["车削", "车", "车床加工", "turning"],
                "铣削": ["铣削", "铣", "铣床加工", "milling"],
                "钻孔": ["钻孔", "钻", "钻削", "drilling"],
                "磨削": ["磨削", "磨", "磨床加工", "grinding"],
                "热处理": ["热处理", "热加工", "heat treatment"],
                "时效处理": ["时效处理", "时效", "aging treatment"],
                "铸造": ["铸造", "浇铸", "翻砂", "casting"],
                "焊接": ["焊接", "焊", "熔焊", "welding"],
                "表面处理": ["表面处理", "表面加工", "surface treatment"],
                "喷漆": ["喷漆", "喷涂", "涂装", "painting"],
                "淬火": ["淬火", "淬硬", "quenching"],
                "回火": ["回火", "tempering"],
                "退火": ["退火", "annealing"],
                "调质": ["调质", "调质处理", "quenching and tempering"],
                "渗碳": ["渗碳", "渗碳处理", "carburizing"],
                "氮化": ["氮化", "渗氮", "nitriding"],
                "发黑": ["发黑", "发蓝", "发黑处理", "blackening"],
                "镀铬": ["镀铬", "镀硬铬", "chromium plating"],
                "镀锌": ["镀锌", "电镀锌", "zinc plating"],
                "阳极氧化": ["阳极氧化", "阳极化", "anodizing"],
                "抛光": ["抛光", "打磨", "polishing"],
                "喷砂": ["喷砂", "喷丸", "sand blasting"],
                "拉削": ["拉削", "拉", "broaching"],
                "插削": ["插削", "插", "slotting"],
                "滚齿": ["滚齿", "滚", "hobbing"],
                "插齿": ["插齿", "插", "gear shaping"],
                "剃齿": ["剃齿", "剃", "gear shaving"],
                "珩齿": ["珩齿", "珩", "gear honing"],
                "磨齿": ["磨齿", "磨", "gear grinding"],
                "线切割": ["线切割", "线割", "wire cutting"],
                "电火花": ["电火花", "电蚀", "EDM", "electrical discharge machining"],
                "激光切割": ["激光切割", "激光", "laser cutting"],
                "水切割": ["水切割", "水刀", "water jet cutting"],
                "折弯": ["折弯", "弯曲", "bending"],
                "冲压": ["冲压", "冲", "stamping"],
                "拉伸": ["拉伸", "拉延", "drawing"],
                "旋压": ["旋压", "旋", "spinning"],
                "铆接": ["铆接", "铆", "riveting"],
                "粘接": ["粘接", "胶接", "bonding"],
                "装配": ["装配", "组装", "总装", "assembly"],
                "调试": ["调试", "调整", "调整测试", "debugging"],
                "检验": ["检验", "检测", "测试", "inspection"],
                "包装": ["包装", "打包", "packaging"]
            },
            "equipment": {
                "车床": ["车床", "数控车床", "普通车床", "lathe", "CNC lathe"],
                "铣床": ["铣床", "数控铣床", "加工中心", "milling machine", "CNC milling"],
                "钻床": ["钻床", "台钻", "立式钻床", "drilling machine"],
                "磨床": ["磨床", "平面磨床", "外圆磨床", "grinding machine"],
                "锯床": ["锯床", "带锯床", "圆锯床", "sawing machine"],
                "热处理炉": ["热处理炉", "退火炉", "淬火炉", "heat treatment furnace"],
                "加工中心": ["加工中心", "数控加工中心", "machining center"],
                "镗床": ["镗床", "卧式镗床", "坐标镗床", "boring machine"],
                "拉床": ["拉床", "卧式拉床", "立式拉床", "broaching machine"],
                "插床": ["插床", "插齿机", "slotting machine"],
                "滚齿机": ["滚齿机", "滚", "hobbing machine"],
                "插齿机": ["插齿机", "插", "gear shaping machine"],
                "磨齿机": ["磨齿机", "磨", "gear grinding machine"],
                "线切割机": ["线切割机", "线割机", "wire cutting machine"],
                "电火花机": ["电火花机", "电蚀机", "EDM machine"],
                "激光切割机": ["激光切割机", "激光切割设备", "laser cutting machine"],
                "水切割机": ["水切割机", "水刀", "water jet cutting machine"],
                "折弯机": ["折弯机", "折弯设备", "bending machine"],
                "冲床": ["冲床", "冲压机", "press machine"],
                "液压机": ["液压机", "油压机", "hydraulic press"],
                "剪板机": ["剪板机", "剪床", "shearing machine"],
                "卷板机": ["卷板机", "卷板设备", "plate rolling machine"],
                "校平机": ["校平机", "矫平机", "leveling machine"],
                "抛丸机": ["抛丸机", "喷丸机", "shot blasting machine"],
                "喷砂机": ["喷砂机", "喷砂设备", "sand blasting machine"],
                "喷漆设备": ["喷漆设备", "喷涂设备", "painting equipment"],
                "电镀设备": ["电镀设备", "电镀线", "electroplating equipment"],
                "清洗机": ["清洗机", "清洗设备", "cleaning machine"],
                "三坐标测量机": ["三坐标测量机", "三坐标", "CMM", "coordinate measuring machine"],
                "影像测量仪": ["影像测量仪", "影像仪", "video measuring machine"],
                "粗糙度仪": ["粗糙度仪", "粗糙度测量仪", "roughness tester"],
                "硬度计": ["硬度计", "硬度测量仪", "hardness tester"]
            },
            "tolerances": {
                "IT6": ["IT6", "6级", "精度6级"],
                "IT7": ["IT7", "7级", "精度7级"],
                "IT8": ["IT8", "8级", "精度8级"],
                "H7": ["H7", "H7级", "孔H7"],
                "g6": ["g6", "g6级", "轴g6"],
                "h6": ["h6", "h6级", "轴h6"],
                "js7": ["js7", "js7级", "对称公差"]
            },
            "surface_roughness": {
                "Ra0.8": ["Ra0.8", "▽7", "粗糙度0.8", "0.8"],
                "Ra1.6": ["Ra1.6", "▽6", "粗糙度1.6", "1.6"],
                "Ra3.2": ["Ra3.2", "▽5", "粗糙度3.2", "3.2"],
                "Ra6.3": ["Ra6.3", "▽4", "粗糙度6.3", "6.3"],
                "Ra12.5": ["Ra12.5", "▽3", "粗糙度12.5", "12.5"]
            },
            "features": {
                "孔": ["孔", "通孔", "盲孔", "螺纹孔", "沉头孔", "hole"],
                "平面": ["平面", "面", "端面", "plane", "surface"],
                "槽": ["槽", "键槽", "退刀槽", "沟槽", "groove", "slot"],
                "螺纹": ["螺纹", "螺牙", "thread"],
                "倒角": ["倒角", "倒边", "chamfer"],
                "圆角": ["圆角", "圆边", "fillet", "round"]
            },
            "assemblies": {
                "夹具": ["夹具", "治具", "夹持装置", "fixture", "jig"],
                "轴系": ["轴系", "轴组件", "shaft assembly"],
                "齿轮箱": ["齿轮箱", "变速箱", "gear box"],
                "轴承组件": ["轴承组件", "轴承座组件", "bearing assembly"]
            }
        }

        # 加载语料库
        self.corpus = self._load_corpus()

        # 构建反向索引（别名→标准名）
        self.reverse_index = self._build_reverse_index()

        # 构建同义词集合
        self.synonym_sets = self._build_synonym_sets()

        # 统计信息
        self.stats = self._calculate_stats()

        print(f"  📚 AI Ready语料库初始化完成")
        print(f"     - 来源: {self.corpus_path}")
        print(f"     - 类别数: {self.stats['total_categories']}")
        print(f"     - 标准术语: {self.stats['total_standard_terms']}")
        print(f"     - 别名总数: {self.stats['total_aliases']}")

    def _load_corpus(self) -> Dict[str, Dict[str, List[str]]]:
        """
        加载语料库

        优先加载竞赛提供的语料库文件
        如果文件不存在，使用默认语料库
        """
        if not self.corpus_path.exists():
            print(f"  ⚠ 语料库文件不存在: {self.corpus_path}")
            print(f"  📂 使用默认语料库")
            return self.default_corpus

        try:
            with open(self.corpus_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # 尝试修复JSON格式
            fixed_content = self._fix_json_format(content)

            # 解析JSON
            custom_corpus = json.loads(fixed_content)

            print(f"  📂 加载竞赛语料库: {self.corpus_path}")
            return custom_corpus
        except json.JSONDecodeError as e:
            print(f"  ⚠ 加载竞赛语料库失败 (JSON格式错误): {e}")
            print(f"  📂 使用默认语料库")
            return self.default_corpus
        except Exception as e:
            print(f"  ⚠ 加载竞赛语料库失败: {e}")
            print(f"  📂 使用默认语料库")
            return self.default_corpus

    def _fix_json_format(self, content: str) -> str:
        """修复JSON格式错误"""
        if not content:
            return ""

        text = content

        # 修复尾随逗号
        text = re.sub(r',\s*}', '}', text)
        text = re.sub(r',\s*]', ']', text)

        # 修复无引号的键
        text = re.sub(r'(\{|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', text)

        # 修复对象开始处无引号的键
        text = re.sub(r'{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'{"\1":', text)

        # 修复单引号
        text = text.replace("'", '"')

        return text

    def _build_reverse_index(self) -> Dict[str, Dict[str, str]]:
        """构建反向索引（别名→标准名）"""
        reverse_index = {}

        for category, terms in self.corpus.items():
            reverse_index[category] = {}

            for standard_term, aliases in terms.items():
                # 标准名也加入索引
                reverse_index[category][standard_term.lower()] = standard_term

                for alias in aliases:
                    # 转为小写便于匹配
                    alias_lower = alias.lower()
                    if alias_lower not in reverse_index[category]:
                        reverse_index[category][alias_lower] = standard_term

        return reverse_index

    def _build_synonym_sets(self) -> Dict[str, Set[str]]:
        """构建同义词集合"""
        synonym_sets = {}

        for category, terms in self.corpus.items():
            for standard_term, aliases in terms.items():
                # 创建同义词集合
                synonym_set = set([standard_term.lower()])
                synonym_set.update([alias.lower() for alias in aliases])

                # 添加到同义词集合
                for term in synonym_set:
                    synonym_sets[term] = synonym_set

        return synonym_sets

    def _calculate_stats(self) -> Dict[str, int]:
        """计算语料库统计信息"""
        stats = {
            "total_categories": len(self.corpus),
            "total_standard_terms": 0,
            "total_aliases": 0,
            "categories": {}
        }

        for category, terms in self.corpus.items():
            standard_terms = len(terms)
            aliases = sum(len(aliases) for aliases in terms.values())

            stats["categories"][category] = {
                "standard_terms": standard_terms,
                "aliases": aliases
            }

            stats["total_standard_terms"] += standard_terms
            stats["total_aliases"] += aliases

        return stats

    def standardize_term(self, term: str, category: str = None) -> str:
        """
        标准化术语

        参数：
        term: 需要标准化的术语
        category: 术语类别，如为None则尝试所有类别

        返回：
        标准化后的术语
        """
        if not term or not isinstance(term, str):
            return term

        term_lower = term.lower().strip()

        # 如果指定了类别，只在该类别中查找
        if category and category in self.reverse_index:
            if term_lower in self.reverse_index[category]:
                return self.reverse_index[category][term_lower]

        # 如果未指定类别，尝试所有类别
        elif category is None:
            for cat, index in self.reverse_index.items():
                if term_lower in index:
                    return index[term_lower]

        # 如果未找到匹配，尝试模糊匹配
        if term and len(term) > 1:
            fuzzy_match = self.fuzzy_match(term, category)
            if fuzzy_match:
                return fuzzy_match

        # 如果未找到匹配，返回原术语
        return term

    def standardize_part_name(self, part_name: str) -> str:
        """标准化零件名称"""
        return self.standardize_term(part_name, "part_names")

    def standardize_material(self, material: str) -> str:
        """标准化材料牌号"""
        return self.standardize_term(material, "materials")

    def standardize_process_term(self, process_term: str) -> str:
        """标准化工艺术语"""
        return self.standardize_term(process_term, "process_terms")

    def standardize_equipment(self, equipment: str) -> str:
        """标准化设备名称"""
        return self.standardize_term(equipment, "equipment")

    def standardize_tolerance(self, tolerance: str) -> str:
        """标准化公差"""
        return self.standardize_term(tolerance, "tolerances")

    def standardize_surface_roughness(self, roughness: str) -> str:
        """标准化表面粗糙度"""
        return self.standardize_term(roughness, "surface_roughness")

    def standardize_feature(self, feature: str) -> str:
        """标准化特征名称"""
        return self.standardize_term(feature, "features")

    def standardize_assembly(self, assembly: str) -> str:
        """标准化装配体名称"""
        return self.standardize_term(assembly, "assemblies")

    def standardize_drawing_data(self, drawing_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        标准化整个图纸数据

        参数：
        drawing_data: 图纸解析数据

        返回：
        标准化后的图纸数据
        """
        if not drawing_data:
            return drawing_data

        standardized_data = drawing_data.copy()

        # 1. 标准化零件名称
        if "零件名称" in standardized_data:
            standardized_data["零件名称"] = self.standardize_part_name(
                standardized_data["零件名称"]
            )

        # 2. 标准化总成名称
        if "总成名称" in standardized_data:
            standardized_data["总成名称"] = self.standardize_assembly(
                standardized_data["总成名称"]
            )

        # 3. 标准化材料
        material_fields = ["主要材料", "材料牌号", "材料"]
        for field in material_fields:
            if field in standardized_data and standardized_data[field]:
                standardized_data[field] = self.standardize_material(
                    standardized_data[field]
                )

        # 4. 标准化关键尺寸与公差
        if "关键尺寸与公差" in standardized_data and isinstance(standardized_data["关键尺寸与公差"], list):
            for dim in standardized_data["关键尺寸与公差"]:
                if isinstance(dim, dict):
                    # 标准化标注内容
                    if "标注内容" in dim and dim["标注内容"]:
                        dim["标注内容"] = self._standardize_dimension_content(dim["标注内容"])

                    # 标准化公差
                    if "公差" in dim and dim["公差"]:
                        dim["公差"] = self.standardize_tolerance(dim["公差"])

                    # 标准化数值
                    if "数值" in dim and dim["数值"]:
                        dim["数值"] = self._standardize_dimension_value(dim["数值"])

        # 5. 标准化技术要求
        if "技术条件与要求" in standardized_data and isinstance(standardized_data["技术条件与要求"], list):
            standardized_requirements = []
            for req in standardized_data["技术条件与要求"]:
                if isinstance(req, str):
                    standardized_req = self._standardize_requirement(req)
                    standardized_requirements.append(standardized_req)
                else:
                    standardized_requirements.append(req)
            standardized_data["技术条件与要求"] = standardized_requirements

        # 6. 标准化材料清单（BOM）
        if "材料清单（BOM）" in standardized_data and isinstance(standardized_data["材料清单（BOM）"], list):
            for item in standardized_data["材料清单（BOM）"]:
                if isinstance(item, dict):
                    # 标准化零件名称
                    if "名称" in item and item["名称"]:
                        item["名称"] = self.standardize_part_name(item["名称"])

                    # 标准化材料
                    if "材料" in item and item["材料"]:
                        item["材料"] = self.standardize_material(item["材料"])

        # 7. 标准化部件列表
        if "部件列表" in standardized_data and isinstance(standardized_data["部件列表"], list):
            for item in standardized_data["部件列表"]:
                if isinstance(item, dict):
                    # 标准化零件名称
                    if "零件名称" in item and item["零件名称"]:
                        item["零件名称"] = self.standardize_part_name(item["零件名称"])

                    # 标准化材料
                    if "材料" in item and item["材料"]:
                        item["材料"] = self.standardize_material(item["材料"])

        # 8. 标准化加工特征
        if "加工特征" in standardized_data and isinstance(standardized_data["加工特征"], list):
            for feature in standardized_data["加工特征"]:
                if isinstance(feature, dict):
                    # 标准化特征类型
                    if "特征类型" in feature and feature["特征类型"]:
                        feature["特征类型"] = self.standardize_feature(feature["特征类型"])

        return standardized_data

    def _standardize_dimension_content(self, content: str) -> str:
        """标准化尺寸标注内容"""
        if not content:
            return content

        # 标准化常见标注
        content_lower = content.lower()

        # 直径标注
        if "直径" in content_lower or "φ" in content_lower or "phi" in content_lower:
            return "直径"

        # 半径标注
        if "半径" in content_lower or "r" in content_lower:
            return "半径"

        # 长度标注
        if any(keyword in content_lower for keyword in ["长", "宽", "高", "厚", "深"]):
            return content

        # 角度标注
        if "角度" in content_lower or "°" in content_lower or "度" in content_lower:
            return "角度"

        return content

    def _standardize_dimension_value(self, value: str) -> str:
        """标准化尺寸数值"""
        if not value:
            return value

        # 标准化直径符号
        value = str(value)
        value = value.replace("Φ", "φ")
        value = value.replace("PHI", "φ")

        # 标准化公差符号
        value = value.replace("±", "±")
        value = value.replace("~", "~")

        return value

    def _standardize_requirement(self, requirement: str) -> str:
        """标准化技术要求"""
        if not requirement:
            return requirement

        req = requirement

        # 标准化粗糙度
        roughness_patterns = [
            (r'Ra\s*(\d+\.?\d*)', r'Ra\1'),
            (r'粗糙度\s*(\d+\.?\d*)', r'Ra\1'),
            (r'▽(\d+)', lambda
                m: f'Ra{6.3 if m.group(1) == "4" else 3.2 if m.group(1) == "5" else 1.6 if m.group(1) == "6" else 0.8}')
        ]

        for pattern, replacement in roughness_patterns:
            if callable(replacement):
                req = re.sub(pattern, replacement, req)
            else:
                req = re.sub(pattern, replacement, req)

        # 标准化热处理术语
        heat_treatment_terms = {
            "淬火": "淬火",
            "淬硬": "淬火",
            "quenching": "淬火",
            "回火": "回火",
            "tempering": "回火",
            "退火": "退火",
            "annealing": "退火",
            "调质": "调质",
            "调质处理": "调质"
        }

        for alias, standard in heat_treatment_terms.items():
            if alias in req and standard not in req:
                req = req.replace(alias, standard)

        return req

    def get_related_terms(self, term: str, category: str = None) -> List[str]:
        """
        获取相关术语（同义词）

        参数：
        term: 术语
        category: 术语类别

        返回：
        相关术语列表
        """
        standardized = self.standardize_term(term, category)

        if not standardized or standardized == term:
            return []

        # 在指定类别中查找
        if category and category in self.corpus and standardized in self.corpus[category]:
            return self.corpus[category][standardized]

        # 在所有类别中查找
        for cat, terms in self.corpus.items():
            if standardized in terms:
                return terms[standardized]

        return []

    def get_synonyms(self, term: str) -> Set[str]:
        """获取同义词集合"""
        term_lower = term.lower()
        return self.synonym_sets.get(term_lower, {term_lower})

    def is_synonym(self, term1: str, term2: str) -> bool:
        """判断两个术语是否为同义词"""
        term1_lower = term1.lower()
        term2_lower = term2.lower()

        if term1_lower == term2_lower:
            return True

        synonym_set1 = self.synonym_sets.get(term1_lower, {term1_lower})
        synonym_set2 = self.synonym_sets.get(term2_lower, {term2_lower})

        return bool(synonym_set1.intersection(synonym_set2))

    def fuzzy_match(self, term: str, category: str = None, threshold: float = 0.6) -> Optional[str]:
        """
        模糊匹配术语

        参数：
        term: 需要匹配的术语
        category: 术语类别
        threshold: 相似度阈值

        返回：
        匹配的标准术语，如无匹配返回None
        """
        if not term:
            return None

        term_lower = term.lower()
        best_match = None
        best_score = 0.0

        # 确定搜索范围
        categories = [category] if category else self.corpus.keys()

        for cat in categories:
            if cat not in self.corpus:
                continue

            for standard_term, aliases in self.corpus[cat].items():
                # 检查标准名
                standard_lower = standard_term.lower()
                score = self._calculate_similarity(term_lower, standard_lower)

                if score > best_score and score >= threshold:
                    best_score = score
                    best_match = standard_term

                # 检查别名
                for alias in aliases:
                    alias_lower = alias.lower()
                    score = self._calculate_similarity(term_lower, alias_lower)

                    if score > best_score and score >= threshold:
                        best_score = score
                        best_match = standard_term

        return best_match

    def _calculate_similarity(self, str1: str, str2: str) -> float:
        """计算字符串相似度（Jaccard相似度）"""
        if str1 == str2:
            return 1.0

        if not str1 or not str2:
            return 0.0

        # 计算Jaccard相似度
        set1 = set(str1)
        set2 = set(str2)

        intersection = len(set1.intersection(set2))
        union = len(set1.union(set2))

        if union == 0:
            return 0.0

        return intersection / union

    def get_corpus_summary(self) -> Dict[str, Any]:
        """获取语料库摘要"""
        return self.stats

    def export_corpus(self, output_path: str = None) -> bool:
        """
        导出语料库到文件

        参数：
        output_path: 输出文件路径

        返回：
        成功返回True，失败返回False
        """
        if output_path is None:
            output_path = self.corpus_path

        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(self.corpus, f, indent=2, ensure_ascii=False)
            print(f"  💾 语料库已导出: {output_path}")
            return True
        except Exception as e:
            print(f"  ❌ 导出语料库失败: {e}")
            return False

    def add_term(self, category: str, standard_term: str, aliases: List[str] = None) -> bool:
        """
        添加新术语到语料库

        参数：
        category: 术语类别
        standard_term: 标准术语
        aliases: 别名列表

        返回：
        成功返回True
        """
        if category not in self.corpus:
            self.corpus[category] = {}

        if aliases is None:
            aliases = []

        # 确保标准术语在别名列表中
        if standard_term not in aliases:
            aliases.insert(0, standard_term)

        self.corpus[category][standard_term] = aliases

        # 更新索引
        self.reverse_index = self._build_reverse_index()
        self.synonym_sets = self._build_synonym_sets()
        self.stats = self._calculate_stats()

        return True

    def remove_term(self, category: str, term: str) -> bool:
        """
        从语料库中删除术语

        参数：
        category: 术语类别
        term: 要删除的术语

        返回：
        成功返回True
        """
        if category in self.corpus and term in self.corpus[category]:
            del self.corpus[category][term]

            # 更新索引
            self.reverse_index = self._build_reverse_index()
            self.synonym_sets = self._build_synonym_sets()
            self.stats = self._calculate_stats()

            return True

        return False


# 使用示例
if __name__ == "__main__":
    # 测试语料库管理器
    corpus_manager = CorpusManager()

    # 测试标准化
    test_cases = [
        ("锥齿轮", "part_names"),
        ("45#", "materials"),
        ("车", "process_terms"),
        ("数控车床", "equipment"),
        ("IT7", "tolerances"),
        ("▽7", "surface_roughness"),
        ("通孔", "features")
    ]

    print("\n术语标准化测试:")
    for term, category in test_cases:
        standardized = corpus_manager.standardize_term(term, category)
        synonyms = corpus_manager.get_related_terms(term, category)
        print(f"  {term} → {standardized}")
        if synonyms:
            print(f"    同义词: {', '.join(synonyms[:3])}")

    # 获取语料库摘要
    summary = corpus_manager.get_corpus_summary()
    print(f"\n语料库摘要:")
    print(f"  类别数: {summary['total_categories']}")
    print(f"  标准术语: {summary['total_standard_terms']}")
    print(f"  别名总数: {summary['total_aliases']}")

    # 测试同义词判断
    print(f"\n同义词判断:")
    print(f"  '车削' 和 '车' 是同义词: {corpus_manager.is_synonym('车削', '车')}")
    print(f"  '车削' 和 '铣削' 是同义词: {corpus_manager.is_synonym('车削', '铣削')}")