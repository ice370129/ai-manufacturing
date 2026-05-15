# ai-manufacturing
图纸自动解析、工艺编制与数据入库的AI制造系统
# 🏭 图纸自动解析智能体

## 📋 项目介绍
面向图纸识别、工艺自动编制与数据自动入库的AI制造系统，参加上海电气杯AI+制造大赛。

## ✨ 主要功能
- 📄 **工程图纸智能解析**：自动识别图纸中的尺寸、公差、材料等信息
- 🔧 **工艺规则自动编制**：基于知识库自动生成加工工艺
- 🗃️ **结构化数据自动入库**：将解析结果自动存入数据库
- 📊 **智能报告生成**：自动生成工艺卡片和质检报告

## 🏗️ 系统架构
输入图纸 → 区域分割 → 特征提取 → 工艺推理 → 数据入库 → 报告生成

↓          ↓           ↓           ↓           ↓

视觉模型   语料库管理   规则引擎   知识库系统   可视化服务
## 🚀 快速开始
### 环境要求
- Python 3.8+
- 依赖包：`pip install -r requirements.txt`

### 运行步骤
1. 克隆项目：bash
git clone https://github.com/ice370129/ai-manufacturing.git
2. 安装依赖：bash
pip install -r requirements.txt
3. 配置API密钥（修改config.py）
4. 运行系统：bash
streamlit run app.py
## 📁 项目结构恭喜！🎉 你已经成功将代码上传到GitHub了！

从命令行输出可以看到：

✅ 已成功推送 82 个文件
✅ 总大小: 4.18 MiB
✅ 上传速度: 5.48 MiB/s
✅ 远程仓库已更新: main -> main
📁 查看你的GitHub仓库

现在访问你的仓库，应该能看到所有文件：

https://github.com/ice370129/ai-manufacturing

🔧 需要立即完善的几件事
1. 更新README.md文件（最重要！）

当前README只有简单描述，需要完善：

markdown
# 🏭 图纸自动解析智能体

## 📋 项目介绍
面向图纸识别、工艺自动编制与数据自动入库的AI制造系统，参加上海电气杯AI+制造大赛。

## ✨ 主要功能
- 📄 **工程图纸智能解析**：自动识别图纸中的尺寸、公差、材料等信息
- 🔧 **工艺规则自动编制**：基于知识库自动生成加工工艺
- 🗃️ **结构化数据自动入库**：将解析结果自动存入数据库
- 📊 **智能报告生成**：自动生成工艺卡片和质检报告

## 🏗️ 系统架构

输入图纸 → 区域分割 → 特征提取 → 工艺推理 → 数据入库 → 报告生成

↓          ↓           ↓           ↓           ↓

视觉模型   语料库管理   规则引擎   知识库系统   可视化服务

## 🚀 快速开始
### 环境要求
- Python 3.8+
- 依赖包：`pip install -r requirements.txt`

### 运行步骤
1. 克隆项目：

bash

git clone https://github.com/ice370129/ai-manufacturing.git

2. 安装依赖：

bash

pip install -r requirements.txt

3. 配置API密钥（修改config.py）
4. 运行系统：

bash

streamlit run app.py

## 📁 项目结构

ai制造系统 v1.0/

├── app.py                          # Streamlit主应用

├── config.py                       # 配置文件

├── requirements.txt                # 依赖包

├── core/                           # 核心引擎

│   ├── drawing_parser.py          # 图纸解析器

│   ├── corpus_manager.py          # 语料库管理

│   ├── rule_engine.py             # 工艺规则引擎

│   ├── knowledge_base.py          # 知识库系统

│   └── data_integration.py        # 数据入库模块

├── services/                       # 服务层

│   ├── visualization.py           # 可视化服务

│   └── reporting.py               # 报告生成服务

├── data/                           # 数据目录

│   ├── knowledge_base/            # 知识库数据

│   └── corpus/                    # 语料库数据

├── input_drawings/                 # 输入图纸目录

├── output/                         # 输出目录

└── README.md                       # 说明文档
## 🎯 技术特点
1. **多模态融合**：结合视觉与文本信息
2. **知识蒸馏**：从专家经验中学习规则
3. **检索增强**：基于历史案例进行推理
4. **规则复核**：确保工艺准确性
5. **人工闭环**：支持人工校验与优化

## 📄 比赛相关信息
- **赛事名称**：上海电气杯AI+制造大赛
- **场景分类**：设计
- **场景名称**：面向图纸识别、工艺自动编制与数据自动入库的图纸自动解析场景
- **效能目标**：相比人工50%以上工艺编制速度提升

## 📝 许可证
MIT License
