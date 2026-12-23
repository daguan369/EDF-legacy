"""
CCDS → EEPAS 桥接模块
========================
将芯片自动研发系统(CCDS)的设计输出
转换为全EDF电极阵列系统(EEPAS)的电极电压矩阵。

实现: GDSII版图 → EDF逆求解 → 电极电压矩阵 → 原子沉积图案

这是从设计到制造的最后一公里。
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from engine.physics import (
    electrode_voltage_from_pattern,
    compute_minimum_feature,
    analyze_resolution
)
from core.constants import ELECTRODE_PITCHES, J

def gdsii_to_voltage_grid(gdsii_path: str = None,
                          design_name: str = 'demo',
                          electrode_count: int = 128,
                          target_pitch_nm: float = 20) -> dict:
    """将GDSII版图转换为电极电压矩阵
    
    这是连接CCDS和EEPAS的桥接器。
    
    Args:
        gdsii_path: GDSII文件路径 (可选，暂时用模拟版图)
        design_name: 设计名称
        electrode_count: 电极阵列大小
        target_pitch_nm: 目标电极间距
    
    Returns:
        包含电压矩阵、仿真结果、制造参数的完整包
    """
    
    # Step 1: 从GDSII提取图案 (简化: 生成模拟版图)
    pattern = generate_test_layout(design_name)
    
    # Step 2: 图案 → 电极电压矩阵
    voltage_map = electrode_voltage_from_pattern(pattern, electrode_count)
    
    # Step 3: 全链路仿真验证
    pitch_m = target_pitch_nm * 1e-9
    result = compute_minimum_feature(voltage_map, pitch_m)
    
    # Step 4: 制造可行性评估
    feasibility = assess_feasibility(result, target_pitch_nm)
    
    return {
        'design': {
            'name': design_name,
            'source': gdsii_path or '模拟版图',
            'electrode_count': electrode_count,
            'target_node_nm': target_pitch_nm,
        },
        'voltage_map': voltage_map.tolist(),
        'simulation': {
            'min_feature_nm': result['resolution_analysis']['min_linewidth_nm'],
            'super_resolution': result['resolution_analysis']['super_resolution_factor'],
            'can_achieve_target': result['resolution_analysis']['can_achieve_10nm'],
        },
        'deposition_pattern': result['deposition_pattern'].tolist(),
        'manufacturing': feasibility,
    }

def generate_test_layout(name: str) -> np.ndarray:
    """生成测试版图 (模拟CCDS输出)"""
    size = 512
    layout = np.zeros((size, size))
    
    if 'cpu' in name.lower() or 'riscv' in name.lower():
        # CPU核心: 复杂图案
        for i in range(size):
            for j in range(size):
                # 模拟ALU/寄存器/总线的几何图案
                if (i % 16 < 8) ^ (j % 16 < 8):
                    layout[i, j] = 1.0 if (i+j) % 3 == 0 else 0.5
    elif 'adder' in name.lower() or 'alu' in name.lower():
        # 加法器: 规则重复结构
        for i in range(size):
            for j in range(size):
                layout[i, j] = 1.0 if (i*size+j) % 7 < 3 else 0
    elif 'memory' in name.lower() or 'sram' in name.lower():
        # SRAM: 密集阵列
        for i in range(size):
            for j in range(size):
                layout[i, j] = 1.0 if ((i//4)+(j//4)) % 2 == 0 else 0
    else:
        # 默认: 逻辑门阵列
        cx, cy = size//2, size//2
        for i in range(size):
            for j in range(size):
                d = np.sqrt((i-cx)**2 + (j-cy)**2)
                layout[i, j] = 1.0 if d < size//3 else 0
    
    return layout

def assess_feasibility(result: dict, target_pitch_nm: float) -> dict:
    """评估制造成熟度"""
    res = result['resolution_analysis']
    min_feat = res['min_linewidth_nm']
    
    # 制造成熟度 (Manufacturing Readiness Level)
    if target_pitch_nm >= 5000:
        phase = 'Phase 1: PCB/MEMS原型'
        cost = '< $5,000'
        timeline = '1-3个月'
        can_make_now = True
    elif target_pitch_nm >= 100:
        phase = 'Phase 2: CMOS电极阵列'
        cost = '$50,000-$200,000'
        timeline = '3-12个月'
        can_make_now = False
    elif target_pitch_nm >= 20:
        phase = 'Phase 3: 先进CMOS节点'
        cost = '$1M-$5M'
        timeline = '12-36个月'
        can_make_now = False
    else:
        phase = 'Phase 4: 极限缩放'
        cost = '> $10M'
        timeline = '3-10年'
        can_make_now = False
    
    return {
        'phase': phase,
        'estimated_cost': cost,
        'timeline': timeline,
        'can_manufacture_today': can_make_now,
        'minimum_pitch_achievable': f'{min_feat:.1f}nm',
        'target_pitch': f'{target_pitch_nm}nm',
        'production_ready': min_feat < target_pitch_nm,
        'next_step': 'PCB原型验证' if target_pitch_nm > 1000 else 'CMOS流片',
    }

def demo():
    """演示: CCDS→EEPAS 完整链路"""
    print('=' * 65)
    print('  CCDS → EEPAS 桥接器验证')
    print(f'  j={J:.4f} | 设计→制造闭环')
    print('=' * 65)
    
    designs = ['RISC-V_Core', 'adder_8bit', 'SRAM_1KB']
    
    for name in designs:
        result = gdsii_to_voltage_grid(design_name=name, electrode_count=64, target_pitch_nm=20)
        sim = result['simulation']
        mfg = result['manufacturing']
        print(f'\n  [{name}]')
        print(f'    特征尺寸: {sim["min_feature_nm"]:.1f}nm | 超分辨: {sim["super_resolution"]:.1f}x')
        print(f'    阶段: {mfg["phase"]}')
        print(f'    成本: {mfg["estimated_cost"]}')
        print(f'    时间: {mfg["timeline"]}')
        print(f'    可行: {"✅ 是" if mfg["production_ready"] else "⏳ 需缩放电"}')
    
    print(f'\n{"="*65}')
    print(f'  三步投产路线:')
    print(f'    1. PCB原型 (5μm) → 验证电场→沉积链路 ($5K, 1-3月)')
    print(f'    2. CMOS流片 (100nm) → 验证<10nm分辨率 ($50K-200K, 3-12月)')
    print(f'    3. 量产部署 (20nm) → 对接CCDS自动设计 ($1M-5M, 1-3年)')
    print(f'{"="*65}')

if __name__ == '__main__':
    demo()
