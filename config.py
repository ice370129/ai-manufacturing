#!/usr/bin/env python3
"""
config.py - 系统配置文件 v0.4.2
功能：集中管理所有配置参数
设计理念：一处配置，全局生效
特点：修复缺失变量，确保语料库加载正常
"""

import os
from pathlib import Path

# ========== 项目根目录 ==========
PROJECT_ROOT = Path(__file__).parent

# ========== 系统模式配置 ==========
SYSTEM_MODE = "production"  # production/development/debug
MODEL_PROVIDER = "zhipuai"  # zhipuai/competition_local
COMPETITION_ENABLED = False  # 是否启用竞赛模式

# ========== API配置 ==========
# 智谱AI配置
ZHIPU_API_KEY = "8d0a9e145c4743969835167821a82b40.XGC8PnrEDKHValEz"  # 请替换为您的API密钥
MODEL_NAME = "glm-4.6v-flash"  # 模型名称
MAX_TOKENS = 4000  # 最大token数
TEMPERATURE = 0.1  # 温度参数，越低越确定
TOP_P = 0.7  # 核采样参数

# 竞赛环境配置
COMPETITION_MODEL_NAME = "QWEN3-VL-235B"  # 竞赛用模型
COMPETITION_MAX_CONCURRENT = 3  # 竞赛环境并发数
COMPETITION_REQUEST_INTERVAL = 1.0  # 请求间隔

# API超时和重试
API_TIMEOUT = 120  # 秒
MAX_RETRIES = 3  # 最大重试次数
RETRY_DELAY = 3.0  # 重试延迟

# ========== 文件路径配置 ==========
# 输入输出目录
INPUT_DRAWINGS_FOLDER = PROJECT_ROOT / "input_drawings"
OUTPUT_FOLDER = PROJECT_ROOT / "output"
OUTPUT_RESULTS_FOLDER = OUTPUT_FOLDER / "results"
OUTPUT_REPORTS_FOLDER = OUTPUT_FOLDER / "reports"
OUTPUT_PROCESS_CARDS_FOLDER = OUTPUT_FOLDER / "process_cards"
OUTPUT_DEBUG_FOLDER = OUTPUT_FOLDER / "debug"

# 数据目录
DATA_DIR = PROJECT_ROOT / "data"
KNOWLEDGE_BASE_DIR = DATA_DIR / "knowledge_base"
CORPUS_DIR = DATA_DIR / "corpus"  # 语料库目录

# AI Ready语料库文件
AI_READY_CORPUS_PATH = CORPUS_DIR / "ai_ready_corpus.json"

# 数据库文件
DATABASE_PATH = DATA_DIR / "drawing_parser.db"

# 知识库文件配置
HISTORICAL_CASES_FILE = KNOWLEDGE_BASE_DIR / "historical_cases.json"
RULES_FILE = KNOWLEDGE_BASE_DIR / "rules.json"

# ========== 提示词模板 ==========
PROMPT_TEMPLATES = {
    "default": """你是一个专业的机械图纸解析AI。请从这张工程图纸中提取结构化信息，以JSON格式返回。

请提取以下信息：
1. 零件基本信息
   - 零件名称
   - 零件图号
   - 总成名称（如果是装配图）
   - 主要材料/材料牌号
   - 毛坯类型

2. 关键尺寸与公差
   - 尺寸标注（如φ30、长度100等）
   - 公差要求（如±0.01、H7等）
   - 形位公差
   - 表面粗糙度

3. 技术条件与要求
   - 热处理要求
   - 表面处理
   - 装配要求
   - 其他特殊要求

4. 材料清单（如果是装配图）
   - 各部件名称、图号、数量、材料
   - 标准件信息

5. 加工特征识别
   - 孔特征（位置、尺寸、精度）
   - 平面特征
   - 槽特征
   - 螺纹特征
   - 特殊特征

注意：
1. 尺寸标注要区分直径φ和半径R
2. 材料牌号要准确，如HT200、45钢
3. 公差标注要完整，如φ30±0.01
4. 如果信息不明确，用空字符串表示
5. 不要添加任何解释性文字，只返回JSON

返回格式示例：
{
  "零件名称": "轴",
  "零件图号": "Z-001",
  "主要材料": "45钢",
  "关键尺寸与公差": [
    {"标注内容": "轴径", "数值": "φ30", "公差": "±0.01"},
    {"标注内容": "长度", "数值": "100", "公差": "±0.1"}
  ],
  "技术条件与要求": ["调质处理HRC28-32", "未注倒角C1"],
  "材料清单（BOM）": [],
  "加工特征": []
}""",

    "assembly_drawing": """你是一个专业的装配图解析AI。请从这张装配图中提取结构化信息，以JSON格式返回。

请提取以下信息：
1. 装配体基本信息
   - 总成名称
   - 图号
   - 装配级别（部件/总成）

2. 部件列表
   - 每个部件的序号、名称、图号、数量
   - 每个部件的材料
   - 标准件信息（国标号）

3. 装配技术要求
   - 配合要求
   - 间隙要求
   - 装配顺序
   - 检验要求

4. 装配关系
   - 主要连接方式
   - 定位方式
   - 运动关系

5. 关键装配尺寸
   - 配合尺寸
   - 安装尺寸
   - 位置公差

注意：
1. 区分标准件和自制件
2. 注意国标号的识别
3. 装配技术要求要完整提取
4. 如果信息不明确，用空字符串表示
5. 只返回JSON，不要解释

返回格式示例：
{
  "总成名称": "夹具装配体",
  "图号": "JZ-001",
  "装配级别": "部件装配图",
  "部件列表": [
    {"序号": "1", "零件名称": "夹具体", "图号": "JZ-001-01", "数量": "1", "材料": "HT200"},
    {"序号": "2", "零件名称": "定位销", "图号": "GB/T119", "数量": "2", "材料": "45钢"}
  ],
  "装配技术要求": ["装配后各运动部件灵活", "未注配合为H8/f7"],
  "关键装配尺寸": [
    {"标注内容": "配合间隙", "数值": "0.02-0.05", "公差": ""}
  ]
}""",

    "part_drawing": """你是一个专业的零件图解析AI。请从这张零件图中提取详细的加工信息，以JSON格式返回。

请提取以下信息：
1. 零件详细信息
   - 零件名称
   - 零件图号
   - 材料牌号
   - 热处理要求
   - 毛坯类型

2. 详细尺寸链
   - 所有尺寸标注
   - 所有公差要求
   - 形位公差
   - 表面粗糙度

3. 加工特征分析
   - 孔特征（位置、直径、深度、精度）
   - 面特征（平面、曲面）
   - 槽特征（键槽、退刀槽）
   - 螺纹特征
   - 倒角、圆角

4. 加工技术要求
   - 加工方法建议
   - 检测要求
   - 特殊工艺要求

5. 工艺基准
   - 设计基准
   - 工艺基准
   - 测量基准

注意：
1. 提取要详细完整
2. 注意尺寸链的完整性
3. 加工特征要分类明确
4. 如果信息不明确，用空字符串表示
5. 只返回JSON，不要解释

返回格式示例：
{
  "零件名称": "齿轮轴",
  "零件图号": "CLZ-001",
  "主要材料": "20CrMnTi",
  "热处理要求": "渗碳淬火HRC58-62",
  "关键尺寸与公差": [
    {"标注内容": "齿顶圆直径", "数值": "φ80", "公差": "h6"},
    {"标注内容": "模数", "数值": "2", "公差": ""}
  ],
  "形位公差": ["齿圈径向跳动0.02"],
  "表面粗糙度": ["齿面Ra0.8"],
  "加工特征": [
    {"特征类型": "齿轮", "模数": "2", "齿数": "40", "压力角": "20°"},
    {"特征类型": "轴颈", "直径": "φ30", "长度": "50", "公差": "k6"}
  ]
}"""
}

# ========== 系统功能开关 ==========
KNOWLEDGE_BASE_ENABLED = True
RULE_ENGINE_ENABLED = True
DATABASE_ENABLED = False
ENABLE_DETERMINISTIC = True
DETERMINISTIC_SEED = 42
AUTO_SAVE_TO_DATABASE = False
ENABLE_MANUAL_REVIEW = False
ENABLE_PERFORMANCE_REPORT = True
ENABLE_PROCESS_CARD_GENERATION = True
ENABLE_CORPUS_MANAGER = True  # 语料库开关

# ========== 性能配置 ==========
BATCH_SIZE = 10
MAX_CONCURRENT_REQUESTS = 1  # 默认并发数
REQUEST_INTERVAL = 3.0  # 请求间隔

# 图片处理
IMAGE_MAX_SIZE = (1024, 1024)  # 最大尺寸
IMAGE_QUALITY = 85  # JPEG质量
ENABLE_IMAGE_COMPRESSION = True

# ========== 数据库配置 ==========
DATABASE_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "drawing_parser",
    "user": "postgres",
    "password": "password"
}

# ========== 语料库配置 ==========
CORPUS_CONFIG = {
    "enable_fuzzy_match": True,
    "fuzzy_match_threshold": 0.6,
    "auto_standardize": True,
    "corpus_files": [
        "ai_ready_corpus.json"
    ]
}

# ========== 日志配置 ==========
LOG_LEVEL = "INFO"
LOG_FILE = "system.log"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# ========== 竞赛模式配置 ==========
if COMPETITION_ENABLED:
    # 切换到竞赛模型
    MODEL_NAME = COMPETITION_MODEL_NAME
    MAX_CONCURRENT_REQUESTS = COMPETITION_MAX_CONCURRENT
    REQUEST_INTERVAL = COMPETITION_REQUEST_INTERVAL
    ENABLE_IMAGE_COMPRESSION = True
    IMAGE_MAX_SIZE = (800, 800)
    IMAGE_QUALITY = 75

    # 竞赛环境优化
    API_TIMEOUT = 60
    MAX_RETRIES = 1
    TEMPERATURE = 0.2
    MAX_TOKENS = 3000


# ========== 创建目录 ==========
def create_directories():
    """创建必要的目录"""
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

    return True


# 自动创建目录
create_directories()