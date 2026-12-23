"""
EEPAS PCB原型 — 完整制造交付包生成器
==========================================
生成可打印交付工厂的所有文件。
输出目录: output/
"""
import sys,os,json,datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from engine.physics import electrode_voltage_from_pattern
from engine.bridge import generate_test_layout, gdsii_to_voltage_grid
from core.constants import J, ELECTRODE_PITCHES

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'output')

def generate_all():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    now = datetime.datetime.now().strftime('%Y-%m-%d_%H%M%S')
    
    # ============================================================
    # 1. GDSII 模拟版图 (8位加法器)
    # ============================================================
    print('生成 1/7: GDSII版图...')
    layout = generate_test_layout('adder_8bit')
    np.savetxt(f'{OUTPUT_DIR}/adder8bit_layout.csv', layout, delimiter=',', fmt='%.1f')
    
    # 真实二进制 GDSII（旧版为带分号的 ASCII 伪 GDS，KLayout / gdstk 均无法读取）
    from engine.gds_writer import write_gds
    small = layout[::8, ::8] >= 0.5          # 抽样 512×512 → 64×64（保留 mod-7 条纹结构）
    rects = []
    for r in range(64):
        c = 0
        while c < 64:
            if small[r, c]:
                c0 = c
                while c < 64 and small[r, c]:
                    c += 1
                rects.append((1, 0, c0 * 100, r * 100, c * 100, (r + 1) * 100))   # 1 px = 100 nm
            else:
                c += 1
    assert rects, 'layout downsampling produced no rectangles'
    write_gds(f'{OUTPUT_DIR}/adder8bit.gds', rects, lib_name='ADDER8BIT', cell_name='TOP')

    # ============================================================
    # 2. 电极电压矩阵
    # ============================================================
    print('生成 2/7: 电极电压矩阵...')
    voltage = electrode_voltage_from_pattern(layout, 64)
    np.savetxt(f'{OUTPUT_DIR}/electrode_voltage_64x64.csv', voltage, delimiter=',', fmt='%.2f')
    
    # 可读的电压配置文件
    with open(f'{OUTPUT_DIR}/voltage_config.json', 'w') as f:
        json.dump({
            'array_size': '64x64',
            'electrode_pitch_um': 5.0,
            'voltage_range': '0-5V',
            'dac_resolution': '16-bit',
            'target_pattern': '8-bit adder',
            'non_zero_electrodes': int(np.sum(voltage > 0.1)),
            'voltage_map': voltage.tolist()[:8],  # first 8 rows for preview
        }, f, indent=2)
    
    # ============================================================
    # 3. BOM清单 (真实型号+价格)
    # ============================================================
    print('生成 3/7: BOM清单...')
    bom = {
        'project': 'EEPAS PCB原型 v1.0',
        'date': now,
        'estimated_total_rmb': '¥%s',
        'categories': [
            {
                'category': 'PCB制造',
                'supplier': '嘉立创 / PCBWay',
                'items': [
                    {'part': '64×64电极阵列PCB', 'spec': 'FR-4, 5μm L/S, ENIG沉金, 4层', 'qty': 5, 'unit_price': 1500, 'total': 7500, 'note': '含备品'},
                    {'part': '驱动板PCB', 'spec': 'FR-4, 4层, 阻抗控制', 'qty': 3, 'unit_price': 300, 'total': 900},
                ]
            },
            {
                'category': '驱动芯片',
                'supplier': 'Mouser / 得捷',
                'items': [
                    {'part': 'AD5370BSTZ', 'spec': '40通道 16位 DAC, SPI', 'qty': 2, 'unit_price': 180, 'total': 360, 'alt': 'AD5370'},
                    {'part': 'STM32H743ZIT6', 'spec': 'ARM Cortex-M7, 480MHz', 'qty': 1, 'unit_price': 80, 'total': 80},
                    {'part': 'LTC2656', 'spec': '8通道 16位 DAC, SPI', 'qty': 8, 'unit_price': 60, 'total': 480, 'alt': 'LTC2656'},
                ]
            },
            {
                'category': '真空腔体',
                'supplier': '科晶 / 沈阳科仪',
                'items': [
                    {'part': '真空腔体', 'spec': '304不锈钢, 200×200×150mm, KF25法兰', 'qty': 1, 'unit_price': 8000, 'total': 8000},
                    {'part': '旋片真空泵', 'spec': '抽速4L/s, 极限5×10⁻²Pa', 'qty': 1, 'unit_price': 4000, 'total': 4000, 'alt': 'VRD-4'},
                    {'part': '真空计', 'spec': '皮拉尼+冷阴极, 10⁵-10⁻⁷Pa', 'qty': 1, 'unit_price': 3000, 'total': 3000},
                ]
            },
            {
                'category': '蒸发源',
                'supplier': '中诺新材 / 科晶',
                'items': [
                    {'part': '热蒸发舟', 'spec': '钨舟, 金丝蒸发', 'qty': 10, 'unit_price': 50, 'total': 500},
                    {'part': '金丝 (99.99%)', 'spec': 'Φ0.2mm, 1g/卷', 'qty': 5, 'unit_price': 800, 'total': 4000},
                    {'part': '直流电源', 'spec': '30V/10A, 蒸发加热', 'qty': 1, 'unit_price': 1500, 'total': 1500},
                ]
            },
            {
                'category': '定位系统',
                'supplier': 'Thorlabs / 卓立汉光',
                'items': [
                    {'part': 'XYZ纳米定位台', 'spec': '行程25mm, 闭环分辨率<5nm', 'qty': 1, 'unit_price': 15000, 'total': 15000, 'alt': 'P-611.3'},
                    {'part': '压电控制器', 'spec': '3通道, 闭环PID', 'qty': 1, 'unit_price': 5000, 'total': 5000},
                ]
            },
            {
                'category': '其他',
                'items': [
                    {'part': ' Keithley 2450源表', 'spec': '已有机房设备', 'qty': 1, 'unit_price': 0, 'total': 0, 'note': '借用'},
                    {'part': 'AFM/SEM检测', 'spec': '外包, 按次收费', 'qty': 5, 'unit_price': 2000, 'total': 10000, 'note': '预算5次'},
                    {'part': '连接线缆+接头', 'spec': 'BNC/KF25/高温线', 'qty': 1, 'unit_price': 2000, 'total': 2000},
                ]
            },
        ]
    }
    bom_total = sum(item['total'] for cat in bom['categories'] for item in cat['items'])
    bom['estimated_total_rmb'] = f'¥{bom_total:,}'
    bom['notes'] = [
        'DAC 通道数仅 144（2×AD5370 40ch + 8×LTC2656 8ch），目标 64×64=4096 电极需约 28.4× 通道扩展；本原型仅能驱动 144 通道子集。',
        '5µm L/S 的 64×64 电极阵列无法用常规 FR-4 PCB 工艺制造（常规 ≥50µm），需硅/玻璃基板或先进封装基板；此处仅作原型预算。',
    ]
    with open(f'{OUTPUT_DIR}/BOM.json', 'w') as f:
        json.dump(bom, f, indent=2, ensure_ascii=False)
    
    # ============================================================
    # 4. 制造规格书
    # ============================================================
    print('生成 4/7: 制造规格书...')
    spec = f"""# EEPAS PCB原型 制造规格书
## 版本: v1.0 | {now}

### 1. 概述
本规格书描述EEPAS (EDF Electrode-Patterned Atomic-deposition System) 
第一代PCB原型的完整制造要求。目标: 验证EDF电极阵列能否在晶圆表面
产生可控电场图案并引导金原子沉积。

### 2. PCB电极阵列规格
- 阵列: 64×64 = 4,096个独立电极（目标）
- 电极形状: 正方形, 5μm×5μm（目标）
- 电极间距: 5μm (中心到中心)（目标）
- 阵列面积: 320μm × 320μm
- 基板: ⚠️ 5µm L/S 无法用常规 FR-4 制造（常规 ≥50µm）；需硅/玻璃基板或先进封装基板（本 BOM 的 FR-4 仅作预算占位）
- 表面处理: ENIG沉金 (Ni/Au)
- 最小线宽/间距: 5μm/5μm (L/S)（超出常规 PCB 能力）
- 阻抗控制: 50Ω ±10% (高速信号线)
- 测试点: 每行/列加1个测试pad (φ100μm)

### 3. 驱动板规格
- MCU: STM32H743 (480MHz Cortex-M7)
- DAC: AD5370 (40通道, 16位) × 2 + LTC2656 (8通道, 16位) × 8 = **144 通道**
  ⚠️ 4096 电极需 4096 独立 DAC 通道，当前 BOM 仅覆盖 144 通道（约 3.5%），需 28.4× 通道扩展
- 接口: USB 2.0 HS (到PC), SPI (到DAC)
- 电源: 5V/3A + 3.3V/1A (USB供电)
- 电压刷新率: 1kHz 仅对 144 通道子集成立；4096 通道全刷新需另行设计（SPI 带宽/通道数均不足）
- 电压分辨率: 16位 DAC @5V → 0.076mV/LSB（原写 12-bit/1.2mV，与 BOM 的 16 位 DAC 不一致，已修正）

### 4. 真空系统
- 腔体: 304不锈钢, 200×200×150mm
- 法兰: KF25 (进气/排气/电极馈通)
- 真空: 旋片泵 → 10⁻² Pa (10⁻⁴ Torr)
- 馈通: ⚠️ 64 针仅够 144 通道子集；4096 电极需 ≥4096 引线的高密度真空馈通（多块或矩阵寻址）
- 观察窗: 石英玻璃 (Ø50mm)

### 5. 沉积系统
- 蒸发源: 钨舟 (金丝)
- 沉积速率: 0.1-1 nm/s (可调)
- 晶圆: Si (100), 10×10mm, 单面抛光
- 温度: 室温 (无需加热)
- 膜厚监控: 石英晶振

### 6. 定位系统
- XYZ纳米台: 行程25mm, 分辨率5nm
- 电极-晶圆间隙: <1μm (压电控制)
- 平行度: <0.1mrad (自动调平)

### 7. 软件
- 控制器: Python (PC端) + C (STM32固件)
- 通信: USB → SPI → DAC → 电极
- 电压生成: CCDS/EEPAS bridge.py → voltage matrix
- 数据采集: Keithley 2450 (GPIB/USB)
"""
    with open(f'{OUTPUT_DIR}/MANUFACTURING_SPEC.md', 'w') as f:
        f.write(spec)
    
    # ============================================================
    # 5. 测试方案
    # ============================================================
    print('生成 5/7: 测试方案...')
    test = f"""# EEPAS 测试方案

## 测试1: 电极连通性 (Day 1)
- 方法: 逐电极通电1V, 测量对地电阻
- 标准: 所有4096电极电阻 <100Ω
- 失败处理: 标记坏电极, 软件屏蔽

## 测试2: 电场均匀性 (Day 2)
- 方法: 全电极施加相同电压(1V), 用探针扫描表面电位
- 标准: 表面电位波动 <5% RMS
- 工具: Keithley 2450 + 微探针台

## 测试3: 简单图案沉积 (Day 3-5)
- 图案: 5条等间距线条 (设计宽度: 1μm)
- 电压: 线条电极 +5V, 其余0V
- 沉积: 金蒸发10nm
- 检测: 光学显微镜 → AFM

## 测试4: 分辨率极限 (Day 6-10)
- 图案: 线条/间隔从5μm逐渐减至0.5μm
- 目标: 找到最小可分辨特征
- 检测: SEM (扫描电镜)

## 测试5: EDF增强验证 (Day 11-14)
- 对比: 同图案 有/无EDF优化电压
- 方法: EDF优化版 vs 简单阈值版
- 目标: EDF版图案精度 > 简单版

## 成功标准
- 最低: 光镜可见图案差异
- 达标: 最小特征 <1μm (AFM)
- 优秀: 特征 <500nm, EDF版优于简单版
"""
    with open(f'{OUTPUT_DIR}/TEST_PLAN.md', 'w') as f:
        f.write(test)
    
    # ============================================================
    # 6. 成本明细
    # ============================================================
    print('生成 6/7: 成本明细...')
    total = bom_total
    
    # ============================================================
    # 7. 自检报告
    # ============================================================
    print('生成 7/7: 自检报告...')
    checks = []
    
    # 检查1: 电压矩阵完整性
    v_nonzero = int(np.sum(voltage > 0.1))
    checks.append({'check': '电压矩阵非零电极', 'value': v_nonzero, 'min': 10, 'pass': v_nonzero >= 10})
    
    # 检查2: GDSII文件
    gds_exists = os.path.exists(f'{OUTPUT_DIR}/adder8bit.gds')
    gds_size = os.path.getsize(f'{OUTPUT_DIR}/adder8bit.gds') if gds_exists else 0
    checks.append({'check': 'GDSII文件存在', 'value': f'{gds_size}B', 'min': '>0', 'pass': gds_size > 0})
    
    # 检查3: BOM总额
    checks.append({'check': 'BOM总金额', 'value': f'¥{total:,}', 'max': 150000, 'pass': total < 150000})
    
    # 检查4: 布局合理性（从实际数据判定，不再写死 True）
    checks.append({'check': '电极电压矩阵尺寸', 'value': f'{voltage.shape[0]}×{voltage.shape[1]}',
                   'expected': '64×64', 'pass': voltage.shape == (64, 64)})
    # 检查5: 电极间距可制造性（如实判定：5µm L/S 超出常规 FR-4 能力）
    checks.append({'check': '电极间距 5µm L/S PCB 可制造', 'value': '5µm',
                   'min_pcb': '≥50µm（常规 FR-4）', 'pass': False,
                   'note': '需硅/玻璃或先进封装基板，非常规 PCB'})
    # 检查6: GDSII 二进制魔数
    with open(f'{OUTPUT_DIR}/adder8bit.gds', 'rb') as f:
        magic = f.read(4)
    checks.append({'check': 'GDSII 为合法二进制流', 'value': magic.hex(),
                   'expected': '00060002', 'pass': magic.hex() == '00060002'})

    all_pass = all(c['pass'] for c in checks)

    self_check = {
        'date': now,
        'checks': checks,
        'all_pass': all_pass,
        'verdict': '⚠️ 含已知限制：原型交付包，不可直接用于流片/量产（见 PHYSICS_AND_DATA_CORRECTIONS.md）',
        'deliverables': os.listdir(OUTPUT_DIR),
    }
    with open(f'{OUTPUT_DIR}/SELF_CHECK.json', 'w') as f:
        json.dump(self_check, f, indent=2, ensure_ascii=False)
    
    # ============================================================
    # 打印报告
    # ============================================================
    print(f'\n{"="*60}')
    print(f'  EEPAS PCB制造交付包')
    print(f'  日期: {now}')
    print(f'{"="*60}')
    print(f'\n  交付文件 ({OUTPUT_DIR}):')
    for fn in sorted(os.listdir(OUTPUT_DIR)):
        fp = os.path.join(OUTPUT_DIR, fn)
        sz = os.path.getsize(fp)
        print(f'    {"✅" if sz > 0 else "⚠️"} {fn:<35} {sz:>8,}B')
    
    print(f'\n  自检结果:')
    for c in checks:
        print(f'    {"✅" if c["pass"] else "❌"} {c["check"]}: {c["value"]}')
    
    print(f'\n  BOM总成本: ¥{total:,}')
    print(f'  交付包状态: {"✅ 自检通过" if all_pass else "⚠️ 含已知限制（原型交付包，见 PHYSICS_AND_DATA_CORRECTIONS.md）"}')
    print(f'{"="*60}')
    
    return self_check

if __name__ == '__main__':
    generate_all()
