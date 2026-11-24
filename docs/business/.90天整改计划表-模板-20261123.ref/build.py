#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""90 天整改计划台账 · 建表脚本"""
try:
    import openpyxl
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "openpyxl>=3.1.0"])
    import openpyxl

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.utils import get_column_letter
from datetime import date


def xl_color(css_hex: str) -> str:
    value = css_hex.removeprefix("#").upper()
    if len(value) != 6:
        raise ValueError(f"Expected #RRGGBB, got: {css_hex}")
    return "FF" + value


# 配色（商务蓝 · 沉稳档）
XL_HEAD = xl_color("#1F4E79")
XL_HEAD_TXT = xl_color("#FFFFFF")
XL_SUB = xl_color("#2E75B6")
XL_LIGHT = xl_color("#DEEAF6")
XL_BAND = xl_color("#F2F7FB")
XL_BORDER = xl_color("#BFBFBF")
XL_TXT = xl_color("#1A1A1A")
XL_MUTED = xl_color("#595959")

XL_GREEN_BG = xl_color("#C6EFCE"); XL_GREEN_FG = xl_color("#006100")
XL_RED_BG = xl_color("#FFC7CE");   XL_RED_FG = xl_color("#9C0006")
XL_YEL_BG = xl_color("#FFEB9C");   XL_YEL_FG = xl_color("#9C6500")

thin = Side(style="thin", color=XL_BORDER)
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
BOTTOM = Border(bottom=thin)

F_TITLE = Font(name="微软雅黑", size=14, bold=True, color=XL_HEAD_TXT)
F_HEAD = Font(name="微软雅黑", size=10, bold=True, color=XL_HEAD_TXT)
F_BODY = Font(name="微软雅黑", size=10, color=XL_TXT)
F_MUTED = Font(name="微软雅黑", size=9, color=XL_MUTED)
F_BOLD = Font(name="微软雅黑", size=10, bold=True, color=XL_TXT)

CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
LEFT_TOP = Alignment(horizontal="left", vertical="top", wrap_text=True)

DATA_ROWS = 20          # 台账数据区行数（6 示例 + 14 预留）
R_START = 3
R_END = R_START + DATA_ROWS - 1   # 22

wb = Workbook()
wb.properties.title = "90天整改计划表-模板"

# ============ Sheet 1 · 看板 ============
ds = wb.active
ds.title = "看板"

ds.merge_cells("A1:H1")
c = ds["A1"]
c.value = "90 天整改计划 · 进度看板"
c.font = F_TITLE
c.fill = PatternFill("solid", fgColor=XL_HEAD)
c.alignment = Alignment(horizontal="center", vertical="center")
ds.row_dimensions[1].height = 34

ds["A2"] = "填表日期"
ds["A2"].font = F_MUTED
ds["B2"] = "=IF(COUNTA(整改台账!A3:A22)=0,\"未开始\",TEXT(TODAY(),\"YYYY-MM-DD\"))"
ds["B2"].font = F_MUTED
ds["D2"] = "数据来源"
ds["D2"].font = F_MUTED
ds["E2"] = "整改台账 · 全部公式自动重算"
ds["E2"].font = F_MUTED

# KPI 卡片（第 4-5 行）
kpis = [
    ("A", "总任务", "=COUNTA(整改台账!$A$5:$A$24)"),
    ("C", "已完成", "=COUNTIF(整改台账!$N$5:$N$24,\"已完成\")"),
    ("E", "进行中", "=COUNTIF(整改台账!$N$5:$N$24,\"进行中\")+COUNTIF(整改台账!$N$5:$N$24,\"待验收\")"),
    ("G", "已逾期", "=COUNTIF(整改台账!$P$5:$P$24,\"已逾期\")"),
]
for col, label, formula in kpis:
    lab = ds[f"{col}4"]
    lab.value = label
    lab.font = Font(name="微软雅黑", size=10, color=XL_MUTED)
    lab.alignment = CENTER
    lab.fill = PatternFill("solid", fgColor=XL_LIGHT)
    lab.border = BORDER
    ds.merge_cells(f"{col}4:{get_column_letter(openpyxl.utils.column_index_from_string(col)+1)}4")

    val = ds[f"{col}5"]
    val.value = formula
    val.font = Font(name="微软雅黑", size=22, bold=True, color=XL_HEAD)
    val.alignment = CENTER
    val.fill = PatternFill("solid", fgColor=XL_LIGHT)
    val.border = BORDER
    ds.merge_cells(f"{col}5:{get_column_letter(openpyxl.utils.column_index_from_string(col)+1)}5")

ds.row_dimensions[4].height = 22
ds.row_dimensions[5].height = 38

# 完成率卡
ds.merge_cells("A7:D7")
ds["A7"] = "整体完成率"
ds["A7"].font = Font(name="微软雅黑", size=10, color=XL_MUTED)
ds["A7"].alignment = CENTER
ds["A7"].fill = PatternFill("solid", fgColor=XL_LIGHT)
ds["A7"].border = BORDER
ds.merge_cells("A8:D8")
ds["A8"] = '=IF(COUNTA(整改台账!$A$5:$A$24)=0,"",COUNTIF(整改台账!$N$5:$N$24,"已完成")/COUNTA(整改台账!$A$5:$A$24))'
ds["A8"].number_format = "0.0%"
ds["A8"].font = Font(name="微软雅黑", size=22, bold=True, color=XL_HEAD)
ds["A8"].alignment = CENTER
ds["A8"].fill = PatternFill("solid", fgColor=XL_LIGHT)
ds["A8"].border = BORDER

# 风险提示
ds.merge_cells("F7:H7")
ds["F7"] = "P0 未完成（最高风险）"
ds["F7"].font = Font(name="微软雅黑", size=10, color=XL_MUTED)
ds["F7"].alignment = CENTER
ds["F7"].fill = PatternFill("solid", fgColor=XL_LIGHT)
ds["F7"].border = BORDER
ds.merge_cells("F8:H8")
ds["F8"] = '=COUNTIFS(整改台账!$E$5:$E$24,"P0",整改台账!$N$5:$N$24,"<>已完成")'
ds["F8"].number_format = "0"
ds["F8"].font = Font(name="微软雅黑", size=22, bold=True, color=XL_RED_FG)
ds["F8"].alignment = CENTER
ds["F8"].fill = PatternFill("solid", fgColor=XL_LIGHT)
ds["F8"].border = BORDER

ds.row_dimensions[7].height = 22
ds.row_dimensions[8].height = 38

# 按优先级统计（第 10-14 行）
ds.merge_cells("A10:H10")
ds["A10"] = "按优先级"
ds["A10"].font = F_HEAD
ds["A10"].fill = PatternFill("solid", fgColor=XL_SUB)
ds["A10"].alignment = Alignment(horizontal="left", vertical="center")
ds.row_dimensions[10].height = 22

ds["A11"] = "优先级"; ds["B11"] = "任务数"; ds["C11"] = "已完成"; ds["D11"] = "完成率"
for cell in ("A11", "B11", "C11", "D11"):
    ds[cell].font = F_BOLD
    ds[cell].fill = PatternFill("solid", fgColor=XL_LIGHT)
    ds[cell].alignment = CENTER
    ds[cell].border = BORDER

for i, p in enumerate(["P0", "P1", "P2"]):
    r = 12 + i
    ds[f"A{r}"] = p
    ds[f"B{r}"] = f'=COUNTIF(整改台账!$E$5:$E$24,A{r})'
    ds[f"C{r}"] = f'=COUNTIFS(整改台账!$E$5:$E$24,A{r},整改台账!$N$5:$N$24,"已完成")'
    ds[f"D{r}"] = f'=IF(B{r}=0,"",C{r}/B{r})'
    ds[f"D{r}"].number_format = "0.0%"
    for col in "ABCD":
        ds[f"{col}{r}"].font = F_BODY
        ds[f"{col}{r}"].alignment = CENTER
        ds[f"{col}{r}"].border = BORDER

# 按状态统计（第 16-20 行）
ds.merge_cells("A16:H16")
ds["A16"] = "按状态"
ds["A16"].font = F_HEAD
ds["A16"].fill = PatternFill("solid", fgColor=XL_SUB)
ds["A16"].alignment = Alignment(horizontal="left", vertical="center")
ds.row_dimensions[16].height = 22

ds["A17"] = "状态"; ds["B17"] = "任务数"; ds["C17"] = "人日合计"; ds["D17"] = "占比"
for cell in ("A17", "B17", "C17", "D17"):
    ds[cell].font = F_BOLD
    ds[cell].fill = PatternFill("solid", fgColor=XL_LIGHT)
    ds[cell].alignment = CENTER
    ds[cell].border = BORDER

for i, s in enumerate(["未开始", "进行中", "待验收", "已完成", "已暂缓"]):
    r = 18 + i
    ds[f"A{r}"] = s
    ds[f"B{r}"] = f'=COUNTIF(整改台账!$N$5:$N$24,A{r})'
    ds[f"C{r}"] = f'=SUMIF(整改台账!$N$5:$N$24,A{r},整改台账!$K$5:$K$24)'
    ds[f"D{r}"] = f'=IF(COUNTA(整改台账!$A$5:$A$24)=0,"",B{r}/COUNTA(整改台账!$A$5:$A$24))'
    ds[f"D{r}"].number_format = "0.0%"
    for col in "ABCD":
        ds[f"{col}{r}"].font = F_BODY
        ds[f"{col}{r}"].alignment = CENTER
        ds[f"{col}{r}"].border = BORDER

# 周负载提示（第 23-25 行）
ds.merge_cells("A23:H23")
ds["A23"] = "周资源负载（人日）—— 超 12 人日/周的周次需关注"
ds["A23"].font = F_HEAD
ds["A23"].fill = PatternFill("solid", fgColor=XL_SUB)
ds["A23"].alignment = Alignment(horizontal="left", vertical="center")
ds.row_dimensions[23].height = 22

for i in range(13):
    col = get_column_letter(1 + i)
    cell = ds[f"{col}24"]
    cell.value = f"W{i+1}"
    cell.font = F_BOLD
    cell.fill = PatternFill("solid", fgColor=XL_LIGHT)
    cell.alignment = CENTER
    cell.border = BORDER
    v = ds[f"{col}25"]
    v.value = f"=SUM(周进度!{get_column_letter(5+i)}$3:{get_column_letter(5+i)}$22)"
    v.font = F_BODY
    v.alignment = CENTER
    v.border = BORDER

# 超载条件格式
ds.conditional_formatting.add(
    "A25:M25",
    CellIsRule(operator="greaterThan", formula=["12"],
               fill=PatternFill("solid", bgColor=XL_RED_BG),
               font=Font(name="微软雅黑", size=10, bold=True, color=XL_RED_FG))
)

for col, w in zip("ABCDEFGH", [14, 14, 14, 14, 14, 14, 14, 14]):
    ds.column_dimensions[col].width = w
ds.sheet_view.showGridLines = False

# ============ Sheet 2 · 整改台账 ============
ws = wb.create_sheet("整改台账")

HEADERS = [
    ("编号", 9), ("来源", 13), ("断点描述", 30), ("整改动作", 32),
    ("优先级", 8), ("责任部门", 13), ("责任人", 9),
    ("计划开始", 11), ("计划完成", 11), ("工期(天)", 9), ("工作量(人日)", 10),
    ("验收标准（可验证）", 34), ("验收方式", 11),
    ("状态", 10), ("实际完成", 11), ("逾期判定", 10), ("验收人", 9),
    ("验收结论", 22), ("备注", 24),
]
NCOL = len(HEADERS)
LAST_COL = get_column_letter(NCOL)

ws.merge_cells(f"A1:{LAST_COL}1")
c = ws["A1"]
c.value = "90 天整改计划台账　｜　配套《AI 决策过程可审计性评估报告》使用"
c.font = F_TITLE
c.fill = PatternFill("solid", fgColor=XL_HEAD)
c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
ws.row_dimensions[1].height = 32

ws["A2"] = "填写说明：优先级 P0=90 天内必须完成、P1=180 天、P2=365 天；验收标准必须可验证（「抽 10 笔，10 笔可复现」），不接受「加强管理」类表述。第 3–8 行为示例，正式使用前请删除。"
ws.merge_cells(f"A2:{LAST_COL}2")
ws["A2"].font = F_MUTED
ws["A2"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
ws.row_dimensions[2].height = 30
ws["A2"].fill = PatternFill("solid", fgColor=XL_BAND)

# 表头在第 4 行
HROW = 4
for i, (name, width) in enumerate(HEADERS, start=1):
    cell = ws.cell(row=HROW, column=i, value=name)
    cell.font = F_HEAD
    cell.fill = PatternFill("solid", fgColor=XL_HEAD)
    cell.alignment = CENTER
    cell.border = BORDER
    ws.column_dimensions[get_column_letter(i)].width = width
ws.row_dimensions[HROW].height = 32

D0 = HROW + 1                 # 5
D1 = D0 + DATA_ROWS - 1       # 24

SAMPLES = [
    ("R-01", "F-01 / G6.2", "历史决策无法复现：只保留当前版本，无法还原运行环境",
     "建立版本快照与运行环境归档；补录近 12 个月决策档案", "P0", "模型风险管理部", "张__",
     date(2026, 12, 1), date(2027, 1, 15), 25,
     "抽 10 笔历史决策，10 笔可在 5 分钟内完整复现", "抽样复现", "进行中", None, "", "", ""),
    ("R-02", "F-02 / G3.1", "拒绝决策无法给出单笔理由，仅能提供综合评分",
     "接入单笔解释模块；改造客户沟通话术", "P0", "零售信贷部", "李__",
     date(2026, 12, 1), date(2027, 1, 31), 30,
     "抽 5 笔拒绝决策，5 笔可逐笔说明主要因素及方向", "访谈", "未开始", None, "", "", ""),
    ("R-03", "F-03 / G5.3", "人工复核存在批量通过路径，监督形同虚设",
     "关闭批量通过入口；超 20 笔需二级授权并留痕", "P0", "运营管理部", "王__",
     date(2026, 12, 8), date(2027, 2, 15), 12,
     "系统演示：批量入口已关闭，授权记录可按人查询", "系统演示", "未开始", None, "", "", ""),
    ("R-04", "F-04 / G1.1", "模型台账字段不全，缺最近验证时间与状态",
     "补全台账七个必备字段；建立月度更新机制", "P1", "模型风险管理部", "张__",
     date(2026, 12, 15), date(2027, 2, 28), 8,
     "台账含七个必备字段，随机抽 3 个模型信息齐全", "文档核查", "未开始", None, "", "", ""),
    ("R-05", "F-05 / G2.2", "模型假设与局限未向业务使用方披露",
     "编制模型局限说明；业务方签收确认", "P1", "风险管理部", "赵__",
     date(2027, 1, 5), date(2027, 3, 15), 10,
     "出示 3 份业务方签收记录，签署日期早于上线日期", "文档核查", "未开始", None, "", "", ""),
    ("R-06", "S1.2 / 信贷", "未做代理变量歧视排查",
     "委托外部完成代理变量排查；建立年度复查机制", "P2", "合规部", "陈__",
     date(2027, 2, 1), date(2027, 2, 20), 10,
     "出具排查报告，覆盖 3 个敏感维度及代理变量清单", "文档核查", "未开始", None, "", "", ""),
]

for i in range(DATA_ROWS):
    r = D0 + i
    if i < len(SAMPLES):
        (no, src, issue, action, pri, dept, owner, d1, d2, days, accept, way, status, done, accby, accnote, memo) = SAMPLES[i]
        ws.cell(row=r, column=1, value=no)
        ws.cell(row=r, column=2, value=src)
        ws.cell(row=r, column=3, value=issue)
        ws.cell(row=r, column=4, value=action)
        ws.cell(row=r, column=5, value=pri)
        ws.cell(row=r, column=6, value=dept)
        ws.cell(row=r, column=7, value=owner)
        ws.cell(row=r, column=8, value=d1)
        ws.cell(row=r, column=9, value=d2)
        ws.cell(row=r, column=11, value=days)
        ws.cell(row=r, column=12, value=accept)
        ws.cell(row=r, column=13, value=way)
        ws.cell(row=r, column=14, value=status)
        ws.cell(row=r, column=17, value=accby)
        ws.cell(row=r, column=18, value=accnote)
        ws.cell(row=r, column=19, value=memo)

    # 计算列
    ws.cell(row=r, column=10, value=f'=IF(OR($H{r}="",$I{r}=""),"",$I{r}-$H{r}+1)')
    ws.cell(row=r, column=16, value=f'=IF($I{r}="","",IF($O{r}="",IF($I{r}<TODAY(),"已逾期",""),IF($O{r}<=$I{r},"按期完成","延期完成")))')

    # 样式
    for col in range(1, NCOL + 1):
        cell = ws.cell(row=r, column=col)
        cell.border = BORDER
        cell.font = F_BODY
        if col in (3, 4, 12, 18, 19):
            cell.alignment = LEFT_TOP
        elif col in (8, 9, 15):
            cell.alignment = CENTER
            cell.number_format = "yyyy-mm-dd"
        else:
            cell.alignment = CENTER
        if i >= len(SAMPLES):
            cell.fill = PatternFill("solid", fgColor=XL_BAND)
    ws.row_dimensions[r].height = 46

# 数据验证
dv_pri = DataValidation(type="list", formula1='"P0,P1,P2"', allow_blank=True)
dv_pri.error = "请选择 P0 / P1 / P2"
dv_pri.errorTitle = "取值错误"
ws.add_data_validation(dv_pri)
dv_pri.add(f"E{D0}:E{D1}")

dv_status = DataValidation(type="list", formula1='"未开始,进行中,待验收,已完成,已暂缓"', allow_blank=True)
dv_status.error = "请从下拉列表选择"
dv_status.errorTitle = "取值错误"
ws.add_data_validation(dv_status)
dv_status.add(f"N{D0}:N{D1}")

dv_way = DataValidation(type="list", formula1='"抽样复现,系统演示,文档核查,访谈"', allow_blank=True)
ws.add_data_validation(dv_way)
dv_way.add(f"M{D0}:M{D1}")

# 条件格式
ws.conditional_formatting.add(
    f"P{D0}:P{D1}",
    CellIsRule(operator="equal", formula=['"已逾期"'],
               fill=PatternFill("solid", bgColor=XL_RED_BG),
               font=Font(name="微软雅黑", size=10, bold=True, color=XL_RED_FG))
)
ws.conditional_formatting.add(
    f"P{D0}:P{D1}",
    CellIsRule(operator="equal", formula=['"按期完成"'],
               fill=PatternFill("solid", bgColor=XL_GREEN_BG),
               font=Font(name="微软雅黑", size=10, color=XL_GREEN_FG))
)
ws.conditional_formatting.add(
    f"N{D0}:N{D1}",
    CellIsRule(operator="equal", formula=['"已完成"'],
               fill=PatternFill("solid", bgColor=XL_GREEN_BG))
)
ws.conditional_formatting.add(
    f"N{D0}:N{D1}",
    CellIsRule(operator="equal", formula=['"进行中"'],
               fill=PatternFill("solid", bgColor=XL_YEL_BG))
)
ws.conditional_formatting.add(
    f"N{D0}:N{D1}",
    CellIsRule(operator="equal", formula=['"待验收"'],
               fill=PatternFill("solid", bgColor=XL_LIGHT))
)
ws.conditional_formatting.add(
    f"E{D0}:E{D1}",
    CellIsRule(operator="equal", formula=['"P0"'],
               font=Font(name="微软雅黑", size=10, bold=True, color=XL_RED_FG))
)

ws.freeze_panes = f"C{D0}"
ws.auto_filter.ref = f"A{HROW}:{LAST_COL}{D1}"
ws.sheet_view.showGridLines = False

# ============ Sheet 3 · 周进度 ============
wp = wb.create_sheet("周进度")
wp.merge_cells("A1:R1")
c = wp["A1"]
c.value = "13 周整改进度 · 每格填「本周计划投入人日」，合计行自动汇总资源负载"
c.font = F_TITLE
c.fill = PatternFill("solid", fgColor=XL_HEAD)
c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
wp.row_dimensions[1].height = 30

W_START = date(2026, 11, 24)
HDR = ["编号", "断点（简称）", "责任人", "总人日"]
for i in range(13):
    HDR.append(f"W{i+1}\n{(date.fromordinal(W_START.toordinal() + 7*i)).strftime('%m-%d')}")
HDR.append("合计")

for i, name in enumerate(HDR, start=1):
    cell = wp.cell(row=2, column=i, value=name)
    cell.font = F_HEAD
    cell.fill = PatternFill("solid", fgColor=XL_HEAD)
    cell.alignment = CENTER
    cell.border = BORDER
wp.row_dimensions[2].height = 38

W_DATA = [
    ("R-01", "历史决策不可复现", "张__", [0, 4, 4, 4, 4, 4, 3, 2, 0, 0, 0, 0, 0]),
    ("R-02", "无单笔决策理由", "李__", [0, 4, 4, 4, 4, 3, 3, 3, 3, 2, 0, 0, 0]),
    ("R-03", "干预可批量跳过", "王__", [0, 0, 2, 2, 2, 2, 1, 1, 1, 1, 0, 0, 0]),
    ("R-04", "台账字段不全", "张__", [0, 0, 0, 2, 2, 1, 1, 1, 1, 0, 0, 0, 0]),
    ("R-05", "局限未披露", "赵__", [0, 0, 0, 0, 0, 0, 2, 2, 2, 2, 2, 0, 0]),
    ("R-06", "未做代理变量排查", "陈__", [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 4, 2]),
]

for i in range(DATA_ROWS):
    r = 3 + i
    if i < len(W_DATA):
        no, short, owner, weeks = W_DATA[i]
        wp.cell(row=r, column=1, value=no)
        wp.cell(row=r, column=2, value=short)
        wp.cell(row=r, column=3, value=owner)
        for j, v in enumerate(weeks):
            if v:
                wp.cell(row=r, column=5 + j, value=v)
    wp.cell(row=r, column=4, value=f'=SUMIF(整改台账!$A$5:$A$24,$A{r},整改台账!$K$5:$K$24)')
    wp.cell(row=r, column=18, value=f'=SUM(E{r}:Q{r})')
    for col in range(1, 19):
        cell = wp.cell(row=r, column=col)
        cell.border = BORDER
        cell.font = F_BODY
        cell.alignment = CENTER
        if col >= 5 and col <= 17 and not cell.value:
            cell.fill = PatternFill("solid", fgColor=XL_BAND)

# 合计行
TOTAL_R = 3 + DATA_ROWS   # 23
wp.cell(row=TOTAL_R, column=1, value="合计")
wp.merge_cells(start_row=TOTAL_R, start_column=1, end_row=TOTAL_R, end_column=3)
wp.cell(row=TOTAL_R, column=4, value=f"=SUM(D3:D{DATA_ROWS+2})")
for j in range(13):
    col = get_column_letter(5 + j)
    wp.cell(row=TOTAL_R, column=5 + j, value=f"=SUM({col}3:{col}{DATA_ROWS+2})")
wp.cell(row=TOTAL_R, column=18, value=f"=SUM(R3:R{DATA_ROWS+2})")
for col in range(1, 19):
    cell = wp.cell(row=TOTAL_R, column=col)
    cell.font = Font(name="微软雅黑", size=10, bold=True, color=XL_HEAD_TXT)
    cell.fill = PatternFill("solid", fgColor=XL_SUB)
    cell.alignment = CENTER
    cell.border = BORDER
wp.row_dimensions[TOTAL_R].height = 26

# 人员负载行
LOAD_R = TOTAL_R + 1
wp.cell(row=LOAD_R, column=1, value="是否超载")
wp.merge_cells(start_row=LOAD_R, start_column=1, end_row=LOAD_R, end_column=4)
for j in range(13):
    col = get_column_letter(5 + j)
    wp.cell(row=LOAD_R, column=5 + j,
            value=f'=IF({col}{TOTAL_R}=0,"",IF({col}{TOTAL_R}>12,"超载",""))')
    wp.cell(row=LOAD_R, column=5 + j).alignment = CENTER
    wp.cell(row=LOAD_R, column=5 + j).border = BORDER
wp.cell(row=LOAD_R, column=1).font = F_MUTED
wp.cell(row=LOAD_R, column=1).alignment = CENTER
wp.cell(row=LOAD_R, column=1).border = BORDER
for j in range(13):
    wp.cell(row=LOAD_R, column=5 + j).font = Font(name="微软雅黑", size=9, bold=True, color=XL_RED_FG)

# 周内有人日的格子上浅蓝
wp.conditional_formatting.add(
    f"E3:Q{DATA_ROWS+2}",
    CellIsRule(operator="greaterThan", formula=["0"],
               fill=PatternFill("solid", bgColor=XL_LIGHT))
)

wp.column_dimensions["A"].width = 9
wp.column_dimensions["B"].width = 22
wp.column_dimensions["C"].width = 9
wp.column_dimensions["D"].width = 10
for j in range(13):
    wp.column_dimensions[get_column_letter(5 + j)].width = 6.5
wp.column_dimensions["R"].width = 9
wp.freeze_panes = "E3"
wp.sheet_view.showGridLines = False

# ============ Sheet 4 · 验收记录 ============
ac = wb.create_sheet("验收记录")
ac.merge_cells("A1:J1")
c = ac["A1"]
c.value = "整改验收记录　｜　每次验收单独一行，抽样数量与通过数必须可核"
c.font = F_TITLE
c.fill = PatternFill("solid", fgColor=XL_HEAD)
c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
ac.row_dimensions[1].height = 30

AC_HEAD = [("验收日期", 11), ("对应编号", 10), ("验收项", 26), ("验收方式", 11),
           ("抽样数量", 9), ("通过数量", 9), ("通过率", 9), ("验收结论", 20),
           ("验收人", 9), ("整改要求 / 备注", 30)]

for i, (name, width) in enumerate(AC_HEAD, start=1):
    cell = ac.cell(row=2, column=i, value=name)
    cell.font = F_HEAD
    cell.fill = PatternFill("solid", fgColor=XL_HEAD)
    cell.alignment = CENTER
    cell.border = BORDER
    ac.column_dimensions[get_column_letter(i)].width = width
ac.row_dimensions[2].height = 30

for i in range(15):
    r = 3 + i
    ac.cell(row=r, column=7, value=f'=IF(OR(E{r}="",F{r}="",E{r}=0),"",F{r}/E{r})')
    ac.cell(row=r, column=7).number_format = "0.0%"
    for col in range(1, 11):
        cell = ac.cell(row=r, column=col)
        cell.border = BORDER
        cell.font = F_BODY
        cell.alignment = LEFT if col in (3, 8, 10) else CENTER
        if col == 1:
            cell.number_format = "yyyy-mm-dd"
    ac.row_dimensions[r].height = 30

dv_way2 = DataValidation(type="list", formula1='"抽样复现,系统演示,文档核查,访谈"', allow_blank=True)
ac.add_data_validation(dv_way2)
dv_way2.add("D3:D17")

dv_concl = DataValidation(type="list", formula1='"通过,有条件通过,不通过"', allow_blank=True)
ac.add_data_validation(dv_concl)
dv_concl.add("H3:H17")

ac.conditional_formatting.add("H3:H17",
    CellIsRule(operator="equal", formula=['"通过"'], fill=PatternFill("solid", bgColor=XL_GREEN_BG)))
ac.conditional_formatting.add("H3:H17",
    CellIsRule(operator="equal", formula=['"不通过"'], fill=PatternFill("solid", bgColor=XL_RED_BG)))
ac.conditional_formatting.add("H3:H17",
    CellIsRule(operator="equal", formula=['"有条件通过"'], fill=PatternFill("solid", bgColor=XL_YEL_BG)))

ac.freeze_panes = "A3"
ac.auto_filter.ref = "A2:J17"
ac.sheet_view.showGridLines = False

# ============ Sheet 5 · 使用说明 ============
doc = wb.create_sheet("使用说明")
doc.column_dimensions["A"].width = 4
doc.column_dimensions["B"].width = 108
doc.sheet_view.showGridLines = False

LINES = [
    ("h", "90 天整改计划表 · 使用说明"),
    ("t", ""),
    ("b", "一、这份表解决什么问题"),
    ("p", "评估报告指出「哪里有问题」，这份表回答「谁来改、多久改完、怎么算改完」。"),
    ("p", "没有这张表，整改会停在会议纪要和决心表态上；有了它，每一项都有一个可核对的终点。"),
    ("t", ""),
    ("b", "二、五个工作表的用法"),
    ("p", "看板　　　— 不用填。所有数字由台账与周进度自动汇总，直接截图汇报即可。"),
    ("p", "整改台账　— 核心表。一行一个断点，来源写评估报告的发现编号（如 F-01）或自评表编号（如 G6.2）。"),
    ("p", "周进度　　— 把每项任务的人日拆到 13 周里。合计行看资源负载，超 12 人日/周会标红。"),
    ("p", "验收记录　— 每次验收单独一行，必须填抽样数量与通过数量，通过率自动算。"),
    ("p", "使用说明　— 本页。"),
    ("t", ""),
    ("b", "三、三条填写纪律"),
    ("p", "1. 验收标准必须可验证。「抽 10 笔历史决策，10 笔可在 5 分钟内完整复现」可以；「加强管理」「提升意识」不行。"),
    ("p", "2. 一个断点一行。不要在一行里塞三个问题，也不要为凑数把一个问题拆成三行。"),
    ("p", "3. 状态只往前不往后。验收不通过就退回「进行中」，不要改成「已暂缓」逃避统计。"),
    ("t", ""),
    ("b", "四、优先级口径"),
    ("p", "P0　90 天内必须完成。对应评估报告的一票否决项与高危发现，未完成不得进入下一阶段。"),
    ("p", "P1　180 天内完成。对应中危发现，影响评级从 C 到 B。"),
    ("p", "P2　365 天内完成。改进项，影响评级从 B 到 A。"),
    ("t", ""),
    ("b", "五、逾期判定"),
    ("p", "「逾期判定」列是公式，自动比对当天日期：计划完成日已过且未填实际完成 → 已逾期（红底）；"),
    ("p", "填了实际完成且早于计划完成 → 按期完成（绿底）；晚于计划完成 → 延期完成。"),
    ("p", "不需要手改这一列。"),
    ("t", ""),
    ("b", "六、示例行处理"),
    ("p", "整改台账第 5–10 行、周进度第 3–8 行为示例（对应一份虚构的评估报告）。"),
    ("p", "正式使用前请整行删除，序号从 R-01 重新编。"),
    ("t", ""),
    ("b", "七、配套文件"),
    ("p", "《AI 决策过程可审计性评估报告-模板》—— 发现编号 F-01… 的来源。"),
    ("p", "《AI 决策过程可审计性自评表-金融行业版》—— 检查项编号 G1.1 / S1.1 的来源。"),
    ("p", "《AI 决策过程可审计性评估报告》第九章「复评标准」—— 本表全部完成后，按那五条申请复评。"),
]

r = 1
for kind, text in LINES:
    cell = doc.cell(row=r, column=2, value=text)
    if kind == "h":
        cell.font = Font(name="微软雅黑", size=16, bold=True, color=XL_HEAD)
        doc.row_dimensions[r].height = 34
    elif kind == "b":
        cell.font = Font(name="微软雅黑", size=11, bold=True, color=XL_HEAD)
        doc.row_dimensions[r].height = 26
    elif kind == "p":
        cell.font = Font(name="微软雅黑", size=10, color=XL_TXT)
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        doc.row_dimensions[r].height = 20
    else:
        doc.row_dimensions[r].height = 8
    r += 1

# 打印设置
for sheet in (ws, ac):
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True

wb.save(r"D:/Meta-DGTF-道生三阶模型/docs/business/90天整改计划表-模板-20261123.xlsx")
print("SAVED")
print("sheets:", [s.title for s in wb.worksheets])
print(f"台账数据区: 第 {D0}–{D1} 行")
