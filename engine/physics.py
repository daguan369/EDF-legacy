"""
全EDF电极阵列 — 物理引擎
==========================
电极电场 → EDF场 → 原子迁移 → 沉积图案
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from core.constants import J, Y0, ALPHA_EDF, EPSILON_0, E_CHARGE

def compute_electric_field(voltage_map: np.ndarray, 
                           electrode_pitch_m: float,
                           gap_m: float = 1e-9) -> np.ndarray:
    """从电极电压矩阵计算表面电场分布（启发式演示模型，非泊松求解）

    注意：本函数是 ±5 像素窗口内的 1/r² 叠加，没有求解 ∇²φ=0、没有介质/边界条件，
    单位也是任意的。它只能演示「电压图 → 场图」的流程，不能作为物理可行性依据；
    真实物理结论见 EEPAS v2 项目（out/REPORT.md G1/G2 门）。
    
    Args:
        voltage_map: N×N 电压矩阵 (V)
        electrode_pitch_m: 电极间距 (m)
        gap_m: 电极到晶圆距离 (m)
    
    Returns:
        晶圆表面电场 (V/m)
    """
    N = len(voltage_map)
    # 模拟晶圆表面网格 (分辨率是电极的10倍)
    res = N * 10
    field = np.zeros((res, res))
    
    # 距离衰减因子
    decay = 1.0 / (gap_m * 1e9)  # 归一化
    
    for i in range(N):
        for j in range(N):
            if voltage_map[i, j] != 0:
                # 电极在晶圆表面产生电场
                ci, cj = int((i + 0.5) * 10), int((j + 0.5) * 10)
                for di in range(-5, 6):
                    for dj in range(-5, 6):
                        pi, pj = ci + di, cj + dj
                        if 0 <= pi < res and 0 <= pj < res:
                            dist = np.sqrt(di**2 + dj**2) + 0.1
                            field[pi, pj] += voltage_map[i, j] * decay / (dist**2)
    
    return field

def compute_edf_from_field(electric_field: np.ndarray) -> np.ndarray:
    """从电场计算EDF场 (逐像素)
    
    E_edf(x,y) = exp(-j · |∇φ(x,y)|² / Y₀)

    说明：j=1.6065 为项目历史经验参数 j_eff（非物理常数；√(2π)(e−1)/e≈1.58449），
    且 grad_phi 为任意单位的梯度，本式仅作演示。
    """
    grad_phi_y, grad_phi_x = np.gradient(electric_field)
    grad_norm_sq = grad_phi_x**2 + grad_phi_y**2
    edf = np.exp(-J * grad_norm_sq / Y0)
    return edf

def compute_deposition_pattern(edf_field: np.ndarray, 
                               threshold: float = 0.5) -> np.ndarray:
    """从EDF场计算沉积图案"""
    pattern = np.zeros_like(edf_field)
    edf_max = np.max(edf_field) if np.max(edf_field) > 0 else 1
    grad_y, grad_x = np.gradient(edf_field)
    grad_mag = np.sqrt(grad_x**2 + grad_y**2)
    
    for i in range(edf_field.shape[0]):
        for j in range(edf_field.shape[1]):
            if edf_field[i, j] > threshold * edf_max:
                if grad_mag[i, j] < 1.0:
                    pattern[i, j] = 1.0
                else:
                    pattern[i, j] = 0.5
    
    return pattern

def compute_minimum_feature(voltage_map: np.ndarray,
                           electrode_pitch_m: float) -> dict:
    """全链路仿真: 电压 → 电场 → EDF → 沉积 → 最小特征尺寸"""
    
    # Step 1: 电场
    e_field = compute_electric_field(voltage_map, electrode_pitch_m)
    
    # Step 2: EDF场
    edf = compute_edf_from_field(e_field)
    
    # Step 3: 沉积图案
    pattern = compute_deposition_pattern(edf)
    
    # Step 4: 分析分辨率
    # 找到最小特征尺寸
    res = analyze_resolution(pattern, electrode_pitch_m)
    
    return {
        'electric_field': e_field,
        'edf_field': edf,
        'deposition_pattern': pattern,
        'resolution_analysis': res,
    }

def analyze_resolution(pattern: np.ndarray, 
                       pitch_m: float) -> dict:
    """分析沉积图案的分辨率
    
    测量最小线宽、间距、特征尺寸
    """
    N = len(pattern)
    # 修正：网格 res=N*10 覆盖 N 个电极间距（N*pitch_m），故每像素 = pitch_m/10。
    # 原式 pitch_m*10/N 仅当 N=100 时巧合正确（N=64 时高估 1.5625×）。
    pixel_size = pitch_m / 10.0
    
    # 寻找最小线宽 (连续1的宽度)
    min_linewidth = float('inf')
    for row in pattern:
        run = 0
        for v in row:
            if v > 0.5:
                run += 1
            else:
                if run > 0 and run < min_linewidth:
                    min_linewidth = run
                run = 0
    
    if min_linewidth == float('inf'):
        min_linewidth = 0
    
    min_linewidth_m = min_linewidth * pixel_size
    
    # 电极间距与特征尺寸的比值 (超分辨率因子)
    if pitch_m > 0:
        super_resolution = pitch_m / max(min_linewidth_m, 1e-12)
    else:
        super_resolution = 0
    
    return {
        'min_linewidth_pixels': int(min_linewidth),
        'min_linewidth_m': min_linewidth_m,
        'min_linewidth_nm': min_linewidth_m * 1e9,
        'electrode_pitch_nm': pitch_m * 1e9,
        'super_resolution_factor': super_resolution,
        'can_achieve_10nm': min_linewidth_m < 10e-9,
        'can_achieve_5nm': min_linewidth_m < 5e-9,
        'can_achieve_3nm': min_linewidth_m < 3e-9,
    }

def electrode_voltage_from_pattern(target_pattern: np.ndarray,
                                   electrode_count: int = 64) -> np.ndarray:
    """逆问题: 给定目标沉积图案，反算电极电压
    
    这是ConductorEngine的电极版本
    """
    N = electrode_count
    voltages = np.zeros((N, N))
    
    # 简化反算: 目标图案→电压 = 图案区域设为+V，非图案区域设为0
    factor = len(target_pattern) // N
    for i in range(N):
        for j in range(N):
            # 采样目标图案
            pi, pj = i * factor, j * factor
            if pi < len(target_pattern) and pj < len(target_pattern[0]):
                voltages[i, j] = target_pattern[pi, pj] * 5.0  # 5V驱动
    
    return voltages
