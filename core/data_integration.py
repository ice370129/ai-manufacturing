#!/usr/bin/env python3
"""
utils/deterministic.py - 确定性设置模块
功能：设置随机种子，确保程序运行结果可复现
设计理念：在需要确定性输出的场景下，固定随机数生成器的种子
使用场景：模型训练、数据划分、算法测试等
"""

import os
import random
import numpy as np
import torch


def set_all_seeds(seed: int = 42):
    """
    设置所有随机种子，确保结果可复现

    参数：
    seed: 随机种子，默认为42

    说明：
    1. 设置Python内置随机种子
    2. 设置NumPy随机种子
    3. 设置PyTorch随机种子（包括CPU和CUDA）
    4. 设置环境变量
    """
    # 1. Python内置随机种子
    random.seed(seed)

    # 2. NumPy随机种子
    np.random.seed(seed)

    # 3. PyTorch随机种子
    torch.manual_seed(seed)

    # 4. 如果使用CUDA（GPU），设置CUDA的随机种子
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)  # 如果使用多GPU
        # 以下设置是为了保证卷积操作在CUDA上的确定性，但可能会降低性能
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False

    # 5. 设置环境变量
    os.environ['PYTHONHASHSEED'] = str(seed)

    print(f"✅ 已设置随机种子: {seed}")
    print(f"   - Python随机种子: {seed}")
    print(f"   - NumPy随机种子: {seed}")
    print(f"   - PyTorch随机种子: {seed}")
    if torch.cuda.is_available():
        print(f"   - CUDA随机种子: {seed}")
    print(f"   - 环境变量PYTHONHASHSEED: {seed}")


def get_dataloader_worker_init_fn(seed: int = 42):
    """
    获取DataLoader的worker初始化函数，确保每个worker的随机种子不同

    参数：
    seed: 基础随机种子

    返回：
    初始化函数，用于DataLoader的worker_init_fn参数
    """

    def worker_init_fn(worker_id):
        # 每个worker使用不同的种子，但基于基础种子
        worker_seed = seed + worker_id
        random.seed(worker_seed)
        np.random.seed(worker_seed)
        torch.manual_seed(worker_seed)

    return worker_init_fn


# 使用示例
if __name__ == "__main__":
    # 设置随机种子
    set_all_seeds(42)

    # 测试随机数生成是否可复现
    print("\n测试随机数生成可复现性:")
    print(f"Python随机数: {random.random()}")
    print(f"NumPy随机数: {np.random.random()}")
    print(f"PyTorch随机数: {torch.rand(1).item()}")

    # 再次设置相同种子，应该生成相同的随机数
    set_all_seeds(42)
    print("\n重新设置种子后:")
    print(f"Python随机数: {random.random()}")
    print(f"NumPy随机数: {np.random.random()}")
    print(f"PyTorch随机数: {torch.rand(1).item()}")

