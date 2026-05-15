#!/usr/bin/env python3
"""
services/visualization.py - 可视化服务 v0.5.2
功能：生成各种图表和可视化组件
修复：甘特图时间轴负值、工序重复、工时解析
"""

import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from typing import List, Dict, Any, Optional
import json
import streamlit as st
import re


class VisualizationService:
    """可视化服务类"""

    @staticmethod
    def create_gantt_chart(process_steps: List[Dict[str, Any]]) -> Optional[go.Figure]:
        """
        修复版：创建工艺路线甘特图
        修复：时间轴负值问题、工序重复、工时解析
        """
        if not process_steps or not isinstance(process_steps, list):
            return None

        try:
            # 1. 去重：移除重复的工序
            seen_steps = set()
            unique_steps = []
            for step in process_steps:
                if not isinstance(step, dict):
                    continue

                # 生成唯一标识
                step_key = (
                    str(step.get("name", "")).strip(),
                    str(step.get("equipment", "")).strip(),
                    str(step.get("time", "")).strip()
                )

                if step_key not in seen_steps and step_key[0]:  # 确保工序名称不为空
                    seen_steps.add(step_key)
                    unique_steps.append(step)

            if not unique_steps:
                return None

            # 2. 准备数据
            tasks = []
            start_times = []
            durations = []
            colors = []
            hover_texts = []

            # 颜色映射
            equipment_colors = {
                "车床": "#3498db",
                "铣床": "#2ecc71",
                "钻床": "#e74c3c",
                "磨床": "#f39c12",
                "加工中心": "#9b59b6",
                "热处理炉": "#e67e22",
                "线切割": "#1abc9c",
                "电火花": "#34495e",
                "其他": "#95a5a6"
            }

            # 3. 计算开始时间（确保从0开始）
            current_time = 0.0

            for step in unique_steps:
                task_name = str(step.get("name", "未知工序")).strip()
                equipment = str(step.get("equipment", "未知设备")).strip()
                time_str = str(step.get("time", "1小时")).strip()

                # 解析工时（修复负值问题）
                duration = VisualizationService._parse_time_string(time_str)

                # 确保duration不为负
                duration = max(duration, 0.1)  # 最小0.1小时

                # 记录数据
                tasks.append(task_name)
                start_times.append(current_time)
                durations.append(duration)

                # 构建悬停文本
                param_text = ""
                if "parameters" in step and step["parameters"]:
                    if isinstance(step["parameters"], dict):
                        param_text = "<br>".join([f"{k}: {v}" for k, v in step["parameters"].items()])
                    else:
                        param_text = str(step["parameters"])

                hover_text = f"<b>{task_name}</b><br>"
                hover_text += f"设备: {equipment}<br>"
                hover_text += f"工时: {time_str} ({duration:.1f}小时)<br>"
                if param_text:
                    hover_text += f"参数: {param_text}"

                hover_texts.append(hover_text)

                # 分配颜色
                color = equipment_colors.get(equipment, equipment_colors["其他"])
                colors.append(color)

                current_time += duration

            if not tasks:
                return None

            # 4. 创建甘特图
            fig = go.Figure()

            for i in range(len(tasks)):
                fig.add_trace(go.Bar(
                    y=[tasks[i]],
                    x=[durations[i]],
                    base=[start_times[i]],
                    orientation='h',
                    marker_color=colors[i],
                    text=[f"{durations[i]:.1f}h"],
                    textposition='inside',
                    insidetextanchor='middle',
                    hoverinfo="text",
                    hovertext=[hover_texts[i]],
                    width=0.6
                ))

            # 5. 更新布局
            total_duration = sum(durations)
            xaxis_range = [0, max(total_duration + 1, 5)]  # 确保x轴从0开始，至少显示5小时

            fig.update_layout(
                title={
                    'text': "工艺路线时序图",
                    'y': 0.95,
                    'x': 0.5,
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                xaxis_title="工时（小时）",
                yaxis_title="工序",
                barmode="stack",
                height=max(300, len(tasks) * 50),
                showlegend=False,
                margin=dict(l=20, r=20, t=60, b=20),
                xaxis=dict(
                    range=xaxis_range,
                    dtick=1.0,  # 每小时一个刻度
                    tick0=0,
                    showgrid=True,
                    gridwidth=1,
                    gridcolor='LightGray'
                ),
                yaxis=dict(
                    autorange="reversed",  # 从上到下显示
                    showgrid=True,
                    gridwidth=1,
                    gridcolor='LightGray'
                ),
                plot_bgcolor='white'
            )

            return fig

        except Exception as e:
            st.warning(f"生成甘特图失败: {e}")
            return None

    @staticmethod
    def _parse_time_string(time_str: str) -> float:
        """解析时间字符串，支持多种格式"""
        if not time_str:
            return 1.0

        time_str = str(time_str).lower().strip()

        # 尝试匹配数字
        try:
            # 匹配小数或整数
            match = re.search(r'(\d+(?:\.\d+)?)', time_str)
            if match:
                duration = float(match.group(1))

                # 根据单位调整
                if "分钟" in time_str or "min" in time_str:
                    duration = duration / 60.0
                elif "天" in time_str or "day" in time_str:
                    duration = duration * 8.0  # 假设1天=8工作小时

                return max(duration, 0.1)  # 最小0.1小时
        except:
            pass

        # 默认返回1小时
        return 1.0

    @staticmethod
    def create_feature_pie_chart(feature_summary: Dict[str, Any]) -> Optional[go.Figure]:
        """
        创建特征分布饼图

        参数：
        feature_summary: 特征摘要

        返回：
        Plotly图形对象
        """
        if not feature_summary or not isinstance(feature_summary, dict):
            return None

        try:
            # 准备数据
            labels = []
            values = []

            feature_mapping = {
                "hole_count": "孔特征",
                "plane_count": "平面特征",
                "thread_count": "螺纹特征",
                "slot_count": "槽特征",
                "chamfer_count": "倒角特征",
                "fillet_count": "圆角特征"
            }

            for key, label in feature_mapping.items():
                value = feature_summary.get(key, 0)
                if isinstance(value, (int, float)) and value > 0:
                    labels.append(label)
                    values.append(value)

            if not values or len(values) == 0:
                return None

            # 创建饼图
            fig = go.Figure(data=[go.Pie(
                labels=labels,
                values=values,
                hole=.3,
                textinfo='label+percent',
                hoverinfo='label+value+percent',
                marker_colors=px.colors.qualitative.Set3
            )])

            fig.update_layout(
                title={
                    'text': "加工特征分布",
                    'y': 0.95,
                    'x': 0.5,
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                height=400,
                showlegend=True,
                legend=dict(
                    yanchor="top",
                    y=0.99,
                    xanchor="left",
                    x=1.05
                )
            )

            return fig
        except Exception as e:
            st.warning(f"生成特征饼图失败: {e}")
            return None

    @staticmethod
    def create_process_summary_table(process_steps: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        创建工艺摘要表格

        参数：
        process_steps: 工艺步骤列表

        返回：
        Pandas DataFrame
        """
        if not process_steps or not isinstance(process_steps, list):
            return pd.DataFrame({"提示": ["暂无工艺路线数据"]})

        data = []
        for step in process_steps:
            if not isinstance(step, dict):
                continue

            data.append({
                "工序号": step.get("step_no", ""),
                "工序名称": step.get("name", ""),
                "设备": step.get("equipment", ""),
                "参数": json.dumps(step.get("parameters", {}), ensure_ascii=False)[:50] + "..." if step.get(
                    "parameters") else "",
                "工时": step.get("time", "")
            })

        if not data:
            return pd.DataFrame({"提示": ["暂无有效的工序数据"]})

        return pd.DataFrame(data)

    @staticmethod
    def create_time_distribution_chart(process_steps: List[Dict[str, Any]]) -> Optional[go.Figure]:
        """
        创建工时分布条形图

        参数：
        process_steps: 工艺步骤列表

        返回：
        Plotly图形对象
        """
        if not process_steps or not isinstance(process_steps, list):
            return None

        try:
            # 收集数据
            equipment_times = {}

            for step in process_steps:
                if not isinstance(step, dict):
                    continue

                equipment = str(step.get("equipment", "其他")).strip()
                time_str = str(step.get("time", "1小时")).strip()

                duration = VisualizationService._parse_time_string(time_str)

                if equipment in equipment_times:
                    equipment_times[equipment] += duration
                else:
                    equipment_times[equipment] = duration

            if not equipment_times:
                return None

            # 排序
            sorted_items = sorted(equipment_times.items(), key=lambda x: x[1], reverse=True)
            equipments = [item[0] for item in sorted_items]
            times = [item[1] for item in sorted_items]

            # 创建条形图
            fig = go.Figure(data=[
                go.Bar(
                    x=equipments,
                    y=times,
                    text=[f"{t:.1f}h" for t in times],
                    textposition='auto',
                    marker_color=px.colors.qualitative.Pastel
                )
            ])

            fig.update_layout(
                title={
                    'text': "各设备工时分布",
                    'y': 0.95,
                    'x': 0.5,
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                xaxis_title="设备",
                yaxis_title="工时（小时）",
                height=400
            )

            return fig
        except Exception as e:
            st.warning(f"生成工时分布图失败: {e}")
            return None


# 使用示例
if __name__ == "__main__":
    # 测试数据
    test_steps = [
        {"name": "下料", "equipment": "锯床", "time": "0.5小时"},
        {"name": "粗车", "equipment": "车床", "time": "1.5小时"},
        {"name": "精车", "equipment": "车床", "time": "2小时"},
        {"name": "铣键槽", "equipment": "铣床", "time": "1小时"},
        {"name": "钻孔", "equipment": "钻床", "time": "0.5小时"},
        {"name": "热处理", "equipment": "热处理炉", "time": "4小时"},
        {"name": "磨削", "equipment": "磨床", "time": "1小时"}
    ]

    viz = VisualizationService()

    # 测试甘特图
    fig = viz.create_gantt_chart(test_steps)
    if fig:
        fig.show()

    # 测试工时分布图
    time_fig = viz.create_time_distribution_chart(test_steps)
    if time_fig:
        time_fig.show()

    # 测试表格
    df = viz.create_process_summary_table(test_steps)
    print(df)