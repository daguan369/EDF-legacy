"""
全EDF电极阵列芯片生产系统 — Web服务
======================================
端口: 8894 (独立于CCDS 8892 和虚拟造物 8893)
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
import uvicorn
import numpy as np

from engine.physics import (
    compute_minimum_feature, electrode_voltage_from_pattern,
    analyze_resolution
)
from engine.analyzer import (
    sweep_electrode_pitches, throughput_analysis, compare_vs_euv
)
from core.constants import J, ELECTRODE_PITCHES

app = FastAPI(title="全EDF电极阵列芯片生产系统", version="1.0")

@app.get('/api/health')
def health():
    return {'status': 'ok', 'j': J, 'system': 'EEPAS 全EDF电极阵列', 'port': 8894}

@app.get('/api/sweep')
def sweep():
    """分辨率扫描"""
    return sweep_electrode_pitches()

@app.get('/api/throughput')
def throughput(electrodes: int = 1000000):
    """吞吐量分析"""
    return throughput_analysis(electrodes)

@app.get('/api/compare')
def compare():
    """EDF vs EUV对比"""
    return compare_vs_euv()

@app.get('/api/simulate')
def simulate(pattern: str = 'lines', electrodes: int = 64, pitch_nm: float = 20):
    """全链路仿真: 电压→电场→EDF→沉积"""
    N = electrodes
    voltage = np.zeros((N, N))
    
    if pattern == 'lines':
        for i in range(N):
            for j in range(N):
                if j % 4 < 2: voltage[i, j] = 5.0
    elif pattern == 'checker':
        for i in range(N):
            for j in range(N):
                if (i + j) % 4 < 2: voltage[i, j] = 5.0
    elif pattern == 'dot':
        for i in range(N):
            for j in range(N):
                if i % 8 == 4 and j % 8 == 4: voltage[i, j] = 5.0
    else:
        voltage[N//4:3*N//4, N//4:3*N//4] = 5.0
    
    result = compute_minimum_feature(voltage, pitch_nm * 1e-9)
    res = result['resolution_analysis']
    
    # Simplify output for web
    pattern_2d = result['deposition_pattern']
    pattern_small = pattern_2d[::4, ::4].tolist()  # downsample for web
    
    return {
        'pattern': pattern,
        'electrodes': electrodes,
        'pitch_nm': pitch_nm,
        'min_feature_nm': round(res['min_linewidth_nm'], 1),
        'super_resolution': round(res['super_resolution_factor'], 1),
        'achieve_10nm': res['can_achieve_10nm'],
        'achieve_5nm': res['can_achieve_5nm'],
        'achieve_3nm': res['can_achieve_3nm'],
        'deposition_heatmap': pattern_small,
    }

@app.get('/')
def frontend():
    html_path = os.path.join(os.path.dirname(__file__), 'web', 'index.html')
    if os.path.exists(html_path):
        return FileResponse(html_path)
    return HTMLResponse('<h1>EEPAS</h1>')

@app.get('/dashboard')
def dashboard():
    html_path = os.path.join(os.path.dirname(__file__), 'web', 'dashboard.html')
    if os.path.exists(html_path):
        return FileResponse(html_path)
    return HTMLResponse('<h1>Dashboard</h1>')

@app.get('/oneclick')
def oneclick():
    html_path = os.path.join(os.path.dirname(__file__), 'web', 'oneclick.html')
    if os.path.exists(html_path):
        return FileResponse(html_path)
    return HTMLResponse('<h1>OneClick</h1>')

if __name__ == '__main__':
    print(f'\n  全EDF电极阵列芯片生产系统')
    print(f'  j={J} | 端口: 8894')
    print(f'  颠覆光刻范式 — 原子直接沉积\n')
    uvicorn.run(app, host='0.0.0.0', port=8894, log_level='warning')
