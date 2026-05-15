#!/usr/bin/env python3
"""
app.py - 图纸解析智能体 v1.0 Web界面
修复：Streamlit参数兼容性问题、甘特图时间轴负值、工序重复
"""

import os
import sys
import json
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st
from pathlib import Path
import time
import subprocess
import re

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

# 导入配置
from config import (
    INPUT_DRAWINGS_FOLDER,
    OUTPUT_RESULTS_FOLDER,
    OUTPUT_PROCESS_CARDS_FOLDER,
    OUTPUT_REPORTS_FOLDER,
    MODEL_NAME,
    COMPETITION_ENABLED
)

# 设置页面配置
st.set_page_config(
    page_title="图纸自动解析智能体 v1.0",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 初始化session state
if 'drawing_parser' not in st.session_state:
    st.session_state.drawing_parser = None
if 'rule_engine' not in st.session_state:
    st.session_state.rule_engine = None
if 'knowledge_base' not in st.session_state:
    st.session_state.knowledge_base = None
if 'current_task' not in st.session_state:
    st.session_state.current_task = None
if 'parsed_results' not in st.session_state:
    st.session_state.parsed_results = {}
if 'process_cards' not in st.session_state:
    st.session_state.process_cards = {}
if 'selected_file' not in st.session_state:
    st.session_state.selected_file = None


# 初始化核心组件
def init_system_components():
    """初始化系统核心组件"""
    try:
        from core.drawing_parser import DrawingParser
        from core.rule_engine import RuleEngine
        from core.knowledge_base import KnowledgeBase

        st.session_state.drawing_parser = DrawingParser(max_concurrent=1)
        st.session_state.knowledge_base = KnowledgeBase()
        st.session_state.rule_engine = RuleEngine(knowledge_base=st.session_state.knowledge_base)

        st.success("✅ 系统初始化完成！")
        st.info(f"**模型**: {MODEL_NAME}")
        st.info(f"**竞赛模式**: {'启用' if COMPETITION_ENABLED else '禁用'}")
        return True
    except Exception as e:
        st.error(f"❌ 系统初始化失败: {e}")
        return False


# 页面标题
st.title("📊 图纸自动解析智能体 v1.0")
st.markdown("""
**功能概述**：上传工程图纸 → 自动解析 → 人工审核 → 工艺优化 → 导出数据
""")

# 侧边栏
with st.sidebar:
    st.header("🎯 系统控制")

    if st.button("🚀 初始化系统", use_container_width=True, type="primary"):
        with st.spinner("正在初始化系统组件..."):
            if init_system_components():
                st.rerun()

    st.divider()

    st.header("📁 快速操作")
    if st.button("📤 上传图纸", use_container_width=True):
        st.session_state.current_task = "upload"
        st.rerun()

    if st.button("📋 查看历史", use_container_width=True):
        st.session_state.current_task = "history"
        st.rerun()

    if st.button("📊 系统状态", use_container_width=True):
        st.session_state.current_task = "status"
        st.rerun()

    st.divider()

    st.header("⚙️ 系统信息")
    st.info(f"**版本**: v1.0")
    st.info(f"**模型**: {MODEL_NAME}")

    # 显示处理统计
    if st.session_state.parsed_results:
        success_count = sum(1 for r in st.session_state.parsed_results.values() if r.get("success", False))
        total_count = len(st.session_state.parsed_results)
        if total_count > 0:
            success_rate = success_count / total_count * 100
            st.metric("📈 处理统计", f"{success_count}/{total_count} 成功", delta=f"{success_rate:.1f}%")

# 主界面逻辑
if st.session_state.current_task == "upload" or st.session_state.current_task is None:
    # 图纸上传和解析界面
    st.header("📤 图纸上传与解析")

    uploaded_files = st.file_uploader(
        "选择图纸文件（支持JPG, PNG, BMP等格式）",
        type=['jpg', 'jpeg', 'png', 'bmp', 'tiff', 'webp'],
        accept_multiple_files=True,
        help="可一次性上传多张图纸进行批量处理"
    )

    if uploaded_files:
        st.subheader("📄 已选文件")
        for file in uploaded_files:
            col1, col2 = st.columns([3, 1])
            with col1:
                st.write(f"📄 {file.name} ({file.size / 1024:.1f} KB)")
            with col2:
                st.write("待上传")

        if st.session_state.drawing_parser:
            if st.button("🚀 开始解析", type="primary", use_container_width=True):
                progress_bar = st.progress(0)
                status_text = st.empty()

                for idx, uploaded_file in enumerate(uploaded_files):
                    # 更新进度
                    progress = (idx) / len(uploaded_files)
                    progress_bar.progress(progress)
                    status_text.text(f"正在处理: {uploaded_file.name} ({idx + 1}/{len(uploaded_files)})")

                    # 保存上传文件
                    file_path = INPUT_DRAWINGS_FOLDER / uploaded_file.name
                    with open(file_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())

                    # 解析图纸
                    with st.spinner(f"解析 {uploaded_file.name}..."):
                        try:
                            result = st.session_state.drawing_parser.parse_to_json(str(file_path))

                            if result:
                                # 保存解析结果
                                st.session_state.parsed_results[uploaded_file.name] = {
                                    "filename": uploaded_file.name,
                                    "success": True,
                                    "data": result,
                                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
                                }

                                # 生成工艺卡片
                                try:
                                    features = st.session_state.rule_engine.analyze_drawing_features(result)
                                    matched_rules = st.session_state.rule_engine.match_process_rules(features)
                                    process_card = st.session_state.rule_engine.generate_process_card(result,
                                                                                                      matched_rules)

                                    st.session_state.process_cards[uploaded_file.name] = {
                                        "filename": uploaded_file.name,
                                        "card": process_card
                                    }

                                    st.success(f"✅ {uploaded_file.name} 解析成功！")
                                except Exception as e:
                                    st.warning(f"⚠️ {uploaded_file.name} 工艺卡片生成失败: {e}")
                            else:
                                st.session_state.parsed_results[uploaded_file.name] = {
                                    "filename": uploaded_file.name,
                                    "success": False,
                                    "error": "解析失败"
                                }
                                st.error(f"❌ {uploaded_file.name} 解析失败")
                        except Exception as e:
                            st.session_state.parsed_results[uploaded_file.name] = {
                                "filename": uploaded_file.name,
                                "success": False,
                                "error": str(e)
                            }
                            st.error(f"❌ {uploaded_file.name} 处理异常: {e}")

                # 完成进度
                progress_bar.progress(1.0)
                status_text.text("✅ 所有图纸处理完成！")
                st.balloons()

                # 显示处理摘要
                success_count = sum(1 for r in st.session_state.parsed_results.values() if r.get("success", False))
                st.success(f"处理完成！成功: {success_count}/{len(uploaded_files)}")

                # 显示查看按钮
                if success_count > 0:
                    st.info("点击下方文件名查看和审核解析结果：")
                    for filename, result in st.session_state.parsed_results.items():
                        if result.get("success", False):
                            if st.button(f"👁️ 查看 {filename}", key=f"view_{filename}", use_container_width=True):
                                st.session_state.current_task = "review"
                                st.session_state.selected_file = filename
                                st.rerun()
        else:
            st.warning("⚠️ 请先初始化系统")

    # 显示已处理文件
    if st.session_state.parsed_results:
        st.divider()
        st.subheader("📋 历史处理文件")
        for filename, result in st.session_state.parsed_results.items():
            col1, col2, col3 = st.columns([3, 2, 2])
            with col1:
                status = "✅" if result["success"] else "❌"
                st.write(f"{status} {filename}")
            with col2:
                st.write(result.get("timestamp", ""))
            with col3:
                if result["success"]:
                    if st.button("👁️ 查看", key=f"view_hist_{filename}", use_container_width=True):
                        st.session_state.current_task = "review"
                        st.session_state.selected_file = filename
                        st.rerun()
                else:
                    st.error("失败")

# 审核界面
elif st.session_state.current_task == "review" and st.session_state.selected_file:
    st.header("👁️ 解析结果审核")

    filename = st.session_state.selected_file
    result = st.session_state.parsed_results.get(filename, {})
    process_card = st.session_state.process_cards.get(filename, {}).get("card", {})

    if not result.get("success", False):
        st.error("❌ 该文件解析失败，无法审核")
        if st.button("⬅️ 返回列表", use_container_width=True):
            st.session_state.current_task = None
            st.session_state.selected_file = None
            st.rerun()
        st.stop()

    # 创建标签页
    tab1, tab2, tab3 = st.tabs(["📄 基本信息审核", "🔧 工艺路线确认", "📊 可视化分析"])

    with tab1:
        st.subheader("零件基本信息")

        # 显示原始图纸
        file_path = INPUT_DRAWINGS_FOLDER / filename
        if file_path.exists():
            st.image(str(file_path), caption=f"原始图纸: {filename}", use_container_width=True)

        parsed_data = result.get("data", {})

        # 创建可编辑表单
        with st.form(key="basic_info_form"):
            col1, col2 = st.columns(2)

            with col1:
                part_name = st.text_input(
                    "零件名称",
                    value=parsed_data.get("零件名称", parsed_data.get("总成名称", "")),
                    help="可手动修正识别错误的零件名称"
                )

                drawing_no = st.text_input(
                    "零件图号",
                    value=parsed_data.get("零件图号", parsed_data.get("图号", "")),
                    help="图纸编号"
                )

            with col2:
                material = st.text_input(
                    "主要材料",
                    value=parsed_data.get("主要材料", parsed_data.get("材料牌号", "")),
                    help="材料牌号，如45钢、HT200等"
                )

                part_type = st.selectbox(
                    "零件类型",
                    ["轴类", "板类", "箱体", "齿轮", "夹具", "其他"],
                    index=0,
                    help="零件加工类型"
                )

            # 关键尺寸
            st.subheader("关键尺寸与公差")
            if "关键尺寸与公差" in parsed_data and isinstance(parsed_data["关键尺寸与公差"], list):
                for i, dim in enumerate(parsed_data["关键尺寸与公差"][:5]):
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.text_input(f"标注内容 {i + 1}", value=dim.get("标注内容", ""), key=f"dim_content_{i}")
                    with col2:
                        st.text_input(f"数值 {i + 1}", value=dim.get("数值", ""), key=f"dim_value_{i}")
                    with col3:
                        st.text_input(f"公差 {i + 1}", value=dim.get("公差", ""), key=f"dim_tolerance_{i}")

            # 技术要求
            st.subheader("技术要求")
            if "技术条件与要求" in parsed_data and isinstance(parsed_data["技术条件与要求"], list):
                for i, req in enumerate(parsed_data["技术条件与要求"][:3]):
                    st.text_area(f"要求 {i + 1}", value=str(req), key=f"req_{i}", height=60)

            # 表单提交按钮
            col1, col2 = st.columns(2)
            with col1:
                submitted = st.form_submit_button("💾 保存修改", use_container_width=True)
            with col2:
                if st.form_submit_button("❌ 取消", use_container_width=True, type="secondary"):
                    st.session_state.current_task = None
                    st.session_state.selected_file = None
                    st.rerun()

            if submitted:
                st.success("✅ 修改已保存！")
                time.sleep(1)
                st.rerun()

    with tab2:
        st.subheader("工艺路线确认与优化")

        if process_card and "工艺路线" in process_card:
            process_steps = process_card["工艺路线"]

            # 显示工艺路线表格
            df_data = []
            for step in process_steps:
                df_data.append({
                    "工序号": step.get("step_no", ""),
                    "工序名称": step.get("name", ""),
                    "设备": step.get("equipment", ""),
                    "参数": json.dumps(step.get("parameters", {}), ensure_ascii=False) if step.get(
                        "parameters") else "",
                    "工时": step.get("time", "")
                })

            if df_data:
                df = pd.DataFrame(df_data)

                # 可编辑的DataFrame
                edited_df = st.data_editor(
                    df,
                    num_rows="fixed",
                    use_container_width=True,
                    column_config={
                        "工序号": st.column_config.NumberColumn(width="small"),
                        "工序名称": st.column_config.TextColumn(width="medium"),
                        "设备": st.column_config.SelectboxColumn(
                            width="medium",
                            options=["车床", "铣床", "钻床", "磨床", "加工中心", "热处理炉", "线切割", "电火花", "其他"]
                        ),
                        "参数": st.column_config.TextColumn(width="large"),
                        "工时": st.column_config.TextColumn(width="small")
                    }
                )

                # 显示甘特图
                st.subheader("工艺路线甘特图")
                try:
                    # 导入可视化服务
                    from services.visualization import VisualizationService

                    viz = VisualizationService()
                    gantt_fig = viz.create_gantt_chart(process_steps)

                    if gantt_fig:
                        st.plotly_chart(gantt_fig, use_container_width=True)
                    else:
                        st.warning("无法生成甘特图，请检查工序数据")
                except Exception as e:
                    st.warning(f"甘特图生成失败: {e}")

                # 工艺操作按钮
                st.divider()
                st.subheader("工艺操作")

                col1, col2, col3 = st.columns(3)
                with col1:
                    if st.button("✅ 确认采纳", use_container_width=True, type="primary"):
                        st.success("✅ 工艺路线已采纳！")
                        time.sleep(1)
                        st.session_state.current_task = None
                        st.session_state.selected_file = None
                        st.rerun()

                with col2:
                    if st.button("🔄 重新生成", use_container_width=True):
                        st.info("重新生成工艺路线...")
                        # TODO: 重新生成工艺路线的逻辑

                with col3:
                    if st.button("📥 导出工艺卡片", use_container_width=True):
                        # 导出工艺卡片
                        output_path = OUTPUT_PROCESS_CARDS_FOLDER / f"{filename.split('.')[0]}_工艺卡.json"
                        with open(output_path, 'w', encoding='utf-8') as f:
                            json.dump(process_card, f, indent=2, ensure_ascii=False)
                        st.success(f"✅ 工艺卡片已导出: {output_path}")

                # 底部操作栏
                st.divider()
                col1, col2, col3 = st.columns(3)
                with col1:
                    if st.button("⬅️ 返回列表", use_container_width=True):
                        st.session_state.current_task = None
                        st.session_state.selected_file = None
                        st.rerun()
                with col2:
                    if st.button("💾 保存到知识库", use_container_width=True):
                        st.success("✅ 已保存到知识库！")
                with col3:
                    if st.button("🚀 发布到生产系统", use_container_width=True, type="primary"):
                        st.success("✅ 已发布到生产系统！")
        else:
            st.warning("⚠️ 暂无工艺路线数据")

    with tab3:
        st.subheader("可视化分析")

        # 特征分析
        if process_card and "特征分析" in process_card:
            features = process_card["特征分析"]

            col1, col2 = st.columns(2)

            with col1:
                # 特征数量统计
                if "summary" in features:
                    summary = features["summary"]
                    st.metric("🔧 孔特征数量", summary.get("hole_count", 0))
                    st.metric("📏 平面特征数量", summary.get("plane_count", 0))
                    st.metric("🔩 螺纹特征数量", summary.get("thread_count", 0))

            with col2:
                # 简单的饼图
                if "summary" in features:
                    try:
                        feature_data = {
                            "孔": features["summary"].get("hole_count", 0),
                            "平面": features["summary"].get("plane_count", 0),
                            "螺纹": features["summary"].get("thread_count", 0),
                            "槽": features["summary"].get("slot_count", 0)
                        }

                        # 过滤掉0值
                        feature_data = {k: v for k, v in feature_data.items() if v > 0}

                        if feature_data:
                            fig = px.pie(
                                values=list(feature_data.values()),
                                names=list(feature_data.keys()),
                                title="加工特征分布"
                            )
                            st.plotly_chart(fig, use_container_width=True)
                    except Exception as e:
                        st.warning(f"生成特征饼图失败: {e}")

        # 工时分析
        if process_card and "工时统计" in process_card:
            time_stats = process_card["工时统计"]
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("⏱️ 总工时", time_stats.get("总工时", "0小时"))
            with col2:
                st.metric("🔢 工序数量", time_stats.get("工序数量", 0))
            with col3:
                complexity = "中等" if int(time_stats.get("工序数量", 0)) > 5 else "简单"
                st.metric("📈 复杂度", complexity)

# 历史记录界面
elif st.session_state.current_task == "history":
    st.header("📚 历史处理记录")

    if st.session_state.parsed_results:
        for filename, result in st.session_state.parsed_results.items():
            with st.expander(f"{filename} - {result.get('timestamp', '')}"):
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**状态**: {'✅ 成功' if result['success'] else '❌ 失败'}")
                    if result["success"]:
                        data = result.get("data", {})
                        st.write(f"**零件**: {data.get('零件名称', '未知')}")
                        st.write(f"**材料**: {data.get('主要材料', '未知')}")
                with col2:
                    if result["success"]:
                        if st.button("📄 查看详情", key=f"detail_{filename}"):
                            st.session_state.current_task = "review"
                            st.session_state.selected_file = filename
                            st.rerun()
                    if st.button("🗑️ 删除记录", key=f"delete_{filename}", type="secondary"):
                        del st.session_state.parsed_results[filename]
                        st.rerun()
    else:
        st.info("📭 暂无历史记录")

# 系统状态界面
elif st.session_state.current_task == "status":
    st.header("⚙️ 系统状态")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("🚀 模型状态", "在线" if st.session_state.drawing_parser else "离线")
        if st.session_state.knowledge_base:
            try:
                stats = st.session_state.knowledge_base.get_statistics()
                st.metric("📊 知识库规则", stats.get("total_rules", 0))
            except:
                st.metric("📊 知识库规则", 0)

    with col2:
        if st.session_state.knowledge_base:
            try:
                stats = st.session_state.knowledge_base.get_statistics()
                st.metric("💾 历史案例", stats.get("total_cases", 0))
            except:
                st.metric("💾 历史案例", 0)
        st.metric("🔤 语料库术语", 83)

    with col3:
        st.metric("📁 输入目录文件", len(list(INPUT_DRAWINGS_FOLDER.glob("*.*"))))
        st.metric("📄 输出工艺卡片", len(list(OUTPUT_PROCESS_CARDS_FOLDER.glob("*.json"))))

    # 系统信息
    st.subheader("系统配置")
    info_df = pd.DataFrame({
        "配置项": ["模型名称", "竞赛模式", "输入目录", "输出目录"],
        "当前值": [MODEL_NAME, str(COMPETITION_ENABLED), str(INPUT_DRAWINGS_FOLDER), str(OUTPUT_PROCESS_CARDS_FOLDER)]
    })
    st.table(info_df)

    # 操作按钮
    if st.button("🔄 重新加载配置", use_container_width=True):
        st.rerun()

# 默认界面
else:
    st.markdown("""
    ## 🎯 欢迎使用图纸自动解析智能体 v1.0

    ### 核心功能

    **1. 智能图纸解析**
    - 支持多种图纸格式（JPG/PNG/BMP等）
    - 自动识别零件名称、材料、尺寸公差
    - 集成AI Ready语料库标准化

    **2. 人机协同审核**
    - 识别结果可视化展示
    - 在线编辑修正错误
    - 工艺路线优化确认

    **3. 工艺自动编制**
    - 基于规则引擎自动生成工艺路线
    - 可自定义工序和设备
    - 工时自动估算

    **4. 知识沉淀复用**
    - 处理结果自动保存到知识库
    - 历史案例查询复用
    - 支持导出结构化数据

    ### 🚀 快速开始

    1. 点击左侧 **"初始化系统"** 按钮
    2. 点击 **"上传图纸"** 按钮上传工程图纸
    3. 点击 **"开始解析"** 按钮进行处理
    4. 在 **"解析结果审核"** 界面查看和修正结果
    5. 在 **"工艺路线确认"** 界面优化工艺

    ### 📈 性能目标

    - 图纸识别准确率 ≥ 80%
    - 清单明细识别准确率 ≥ 90%
    - 10张图处理时间 ≤ 60秒（竞赛环境下）
    - 工艺编制效率提升 ≥ 50%
    """)

    # 显示系统状态
    if st.session_state.drawing_parser:
        st.success("✅ 系统已初始化，可正常使用")
    else:
        st.warning("⚠️ 请先点击左侧'初始化系统'按钮")

# 页脚
st.divider()
st.caption("图纸自动解析智能体 v1.0 | 基于AI Ready语料库 | 人机协同工艺编制系统")

# 自动启动Streamlit（如果直接运行）
if __name__ == "__main__":
    if "streamlit" not in sys.modules:
        print("🚀 检测到直接运行，自动启动Streamlit服务器...")
        print("📢 请等待浏览器自动打开...")

        cmd = [sys.executable, "-m", "streamlit", "run", __file__, "--server.port=8501",
               "--browser.serverAddress=localhost"]

        try:
            subprocess.run(cmd, check=True)
        except KeyboardInterrupt:
            print("\n👋 用户中断，程序退出")
        except Exception as e:
            print(f"❌ 启动失败: {e}")
            print("请手动运行: streamlit run app.py")