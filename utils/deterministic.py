#!/usr/bin/env python3
"""
utils/deterministic.py - 确定性模块
功能：设置随机种子，确保结果可复现
设计理念：统一的随机种子管理
核心函数：set_all_seeds - 设置所有随机种子
"""

import random
import numpy as np
import torch
import os

def set_all_seeds(seed: int = 42, cuda_deterministic: bool = False) -> None:
    """
    设置所有随机种子以确保结果可复现
    
    参数：
    seed: 随机种子
    cuda_deterministic: 是否启用CUDA确定性模式（可能降低性能）
    
    返回：
    None
    """
    # Python内置随机模块
    random.seed(seed)
    
    # NumPy
    np.random.seed(seed)
    
    # PyTorch CPU
    torch.manual_seed(seed)
    
    # PyTorch CUDA
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)  # 如果使用多GPU
        
        # CUDA确定性模式（可能降低性能）
        if cuda_deterministic:
            torch.backends.cudnn.deterministic = True
            torch.backends.cudnn.benchmark = False
    
    # 设置环境变量
    os.environ['PYTHONHASHSEED'] = str(seed)
    
    print(f"✅ 随机种子已固定: {seed}")
    if torch.cuda.is_available():
        print(f"   CUDA确定性模式: {'启用' if cuda_deterministic else '禁用'}")

def get_random_state() -> dict:
    """
    获取当前所有随机状态
    
    返回：
    包含所有随机状态的字典
    """
    state = {
        'python_random': random.getstate(),
        'numpy_random': np.random.get_state(),
        'torch_cpu': torch.get_rng_state(),
    }
    
    if torch.cuda.is_available():
        state['torch_cuda'] = torch.cuda.get_rng_state()
        if torch.cuda.device_count() > 1:
            state['torch_cuda_all'] = torch.cuda.get_rng_state_all()
    
    return state

def set_random_state(state: dict) -> None:
    """
    设置所有随机状态
    
    参数：
    state: 包含随机状态的字典
    
    返回：
    None
    """
    if 'python_random' in state:
        random.setstate(state['python_random'])
    
    if 'numpy_random' in state:
        np.random.set_state(state['numpy_random'])
    
    if 'torch_cpu' in state:
        torch.set_rng_state(state['torch_cpu'])
    
    if 'torch_cuda' in state and torch.cuda.is_available():
        torch.cuda.set_rng_state(state['torch_cuda'])
    
    if 'torch_cuda_all' in state and torch.cuda.is_available() and torch.cuda.device_count() > 1:
        torch.cuda.set_rng_state_all(state['torch_cuda_all'])
    
    print("✅ 随机状态已恢复")

def seed_worker(worker_id: int) -> None:
    """
    为DataLoader工作线程设置随机种子
    
    参数：
    worker_id: 工作线程ID
    
    返回：
    None
    """
    worker_seed = torch.initial_seed() % 2**32
    np.random.seed(worker_seed)
    random.seed(worker_seed)

def create_deterministic_generator(seed: int = 42):
    """
    创建确定性随机数生成器
    
    参数：
    seed: 随机种子
    
    返回：
    确定性随机数生成器
    """
    g = torch.Generator()
    g.manual_seed(seed)
    return g

def test_determinism():
    """测试确定性功能"""
    print("测试确定性功能...")
    
    # 设置种子
    set_all_seeds(42)
    
    # 生成一些随机数
    py_random = random.random()
    np_random = np.random.rand()
    torch_random = torch.rand(1).item()
    
    print(f"Python随机数: {py_random:.6f}")
    print(f"NumPy随机数: {np_random:.6f}")
    print(f"PyTorch随机数: {torch_random:.6f}")
    
    # 保存状态
    state1 = get_random_state()
    
    # 再生成一些随机数
    random.random()
    np.random.rand()
    torch.rand(1)
    
    # 恢复状态
    set_random_state(state1)
    
    # 重新生成随机数，应该和之前一样
    py_random2 = random.random()
    np_random2 = np.random.rand()
    torch_random2 = torch.rand(1).item()
    
    print(f"恢复后Python随机数: {py_random2:.6f}")
    print(f"恢复后NumPy随机数: {np_random2:.6f}")
    print(f"恢复后PyTorch随机数: {torch_random2:.6f}")
    
    # 验证是否相同
    assert abs(py_random - py_random2) < 1e-10, "Python随机数不匹配"
    assert abs(np_random - np_random2) < 1e-10, "NumPy随机数不匹配"
    assert abs(torch_random - torch_random2) < 1e-10, "PyTorch随机数不匹配"
    
    print("✅ 确定性测试通过")

if __name__ == "__main__":
    # 运行测试
    test_determinism()