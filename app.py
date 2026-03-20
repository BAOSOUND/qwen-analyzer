"""
千问引用链接提取器 - Streamlit 界面
支持：实时状态更新、Excel 导出、分享链接预留、侧边栏图标
"""

import streamlit as st
import pandas as pd
from datetime import datetime
import sys
import time
import re
import base64
import os
from pathlib import Path
import subprocess
import json

st.set_page_config(
    page_title="千问引用链接提取器",
    page_icon="🔍",
    layout="wide"
)

# ==================== 自定义CSS ====================
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 600;
        background: linear-gradient(135deg, #0066cc 0%, #00aaff 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 1rem;
    }
    .citation-card {
        background-color: white;
        border-radius: 8px;
        padding: 12px;
        margin: 8px 0;
        border: 1px solid #e9ecef;
        border-left: 3px solid #0066cc;
    }
    .status-badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 500;
    }
    .status-success { background-color: #d4edda; color: #155724; }
    .status-info { background-color: #d1ecf1; color: #0c5460; }
    .log-container {
        background-color: #1e1e1e;
        border-radius: 8px;
        padding: 12px;
        height: 280px;
        overflow-y: auto;
        font-family: monospace;
        font-size: 12px;
    }
    .log-line {
        color: #d4d4d4;
        padding: 2px 0;
        font-family: monospace;
    }
    .log-timestamp {
        color: #6c9950;
        margin-right: 12px;
    }
</style>
""", unsafe_allow_html=True)

# ==================== 初始化 ====================
if 'results' not in st.session_state:
    st.session_state.results = []
if 'logs' not in st.session_state:
    st.session_state.logs = []
if 'analysis_complete' not in st.session_state:
    st.session_state.analysis_complete = False
if 'process_output' not in st.session_state:
    st.session_state.process_output = []

# ==================== 函数定义（必须先定义）====================
def add_log(message):
    """添加日志"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    st.session_state.logs.append(f"[{timestamp}] {message}")
    if len(st.session_state.logs) > 200:
        st.session_state.logs = st.session_state.logs[-200:]

def export_excel():
    """导出数据为 Excel 格式"""
    if not st.session_state.results:
        return None
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    Path("results").mkdir(exist_ok=True)
    
    filename = f"results/qianwen_citations_{timestamp}.xlsx"
    
    rows = []
    for r in st.session_state.results:
        for cite in r.get('citations', []):
            rows.append({
                '序号': cite.get('seq', ''),
                '问题': r['question'],
                '网站名': cite.get('source', ''),
                '标题': cite.get('title', ''),
                '链接': cite.get('url', ''),
                '摘要': cite.get('summary', '')[:200],
                '分享链接': r.get('share_link', '')
            })
    
    if rows:
        df = pd.DataFrame(rows)
        
        try:
            from openpyxl import Workbook
            with pd.ExcelWriter(filename, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='引用数据', index=False)
                
                # 调整列宽
                worksheet = writer.sheets['引用数据']
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    worksheet.column_dimensions[column_letter].width = adjusted_width
        except ImportError:
            # 如果没有 openpyxl，尝试 xlsxwriter
            with pd.ExcelWriter(filename, engine='xlsxwriter') as writer:
                df.to_excel(writer, sheet_name='引用数据', index=False)
        
        return filename
    
    return None

def run_analysis_sync(questions, status_placeholder):
    """同步运行分析 - 带实时状态更新"""
    
    # 更新状态：启动中
    status_placeholder.markdown("🔄 **状态:** 正在启动浏览器...")
    add_log(f"开始分析 {len(questions)} 个问题")
    
    # 创建临时问题文件
    temp_questions = Path("temp_questions.txt")
    with open(temp_questions, 'w', encoding='utf-8') as f:
        for q in questions:
            f.write(q + '\n')
    add_log(f"创建临时文件")
    
    # 删除旧结果
    result_file = Path("temp_results.json")
    if result_file.exists():
        result_file.unlink()
    
    add_log("执行分析脚本...")
    status_placeholder.markdown("🔄 **状态:** 正在执行分析，浏览器已打开...")
    
    # 使用 Popen 实时读取输出
    process = subprocess.Popen(
        [sys.executable, "run_qianwen_cli.py", str(temp_questions)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        errors='replace',
        bufsize=1
    )
    
    # 收集输出并更新状态
    output_lines = []
    current_question = 0
    total_questions = len(questions)
    
    while True:
        line = process.stdout.readline()
        if not line:
            break
        line = line.strip()
        if line:
            output_lines.append(line)
            add_log(line)
            st.session_state.process_output = output_lines
            
            # 根据日志内容更新状态
            if "启动浏览器" in line:
                status_placeholder.markdown("🔄 **状态:** 正在启动浏览器...")
            elif "浏览器启动成功" in line:
                status_placeholder.markdown("✅ **状态:** 浏览器已启动，等待登录...")
            elif "检测到已登录状态" in line:
                status_placeholder.markdown("✅ **状态:** 已登录，准备分析...")
            elif "处理第" in line and "个问题" in line:
                # 提取问题编号
                match = re.search(r'处理第 (\d+) 个问题', line)
                if match:
                    current_question = int(match.group(1))
                    status_placeholder.markdown(f"🔄 **状态:** 正在分析第 {current_question}/{total_questions} 个问题...")
            elif "提取到" in line and "条引用" in line:
                # 解析引用数量
                match = re.search(r'提取到 (\d+) 条引用', line)
                if match:
                    count = match.group(1)
                    status_placeholder.markdown(f"✅ **状态:** 问题 {current_question}/{total_questions} 完成，找到 {count} 条引用")
            elif "全部完成" in line:
                status_placeholder.markdown("✅ **状态:** 分析完成！正在生成结果...")
            elif "错误" in line or "失败" in line:
                status_placeholder.markdown(f"⚠️ **状态:** {line[:50]}...")
    
    process.wait()
    add_log(f"子进程结束，返回码: {process.returncode}")
    
    # 清理临时文件
    try:
        temp_questions.unlink()
    except:
        pass
    
    # 读取结果
    if result_file.exists():
        add_log("读取结果文件")
        try:
            with open(result_file, 'r', encoding='utf-8') as f:
                results = json.load(f)
            result_file.unlink()
            
            for i, r in enumerate(results):
                r['question_index'] = i + 1
                st.session_state.results.append(r)
                add_log(f"问题 {i+1}: {r['question'][:50]}... 完成，引用数: {r['citation_count']}")
            
            total_citations = sum(r['citation_count'] for r in results)
            add_log(f"分析完成！共 {len(results)} 个问题，{total_citations} 条引用")
            status_placeholder.markdown(f"✅ **状态:** 分析完成！共处理 {len(results)} 个问题，找到 {total_citations} 条引用")
            st.session_state.analysis_complete = True
            return results
        except Exception as e:
            add_log(f"解析结果失败: {e}")
            status_placeholder.markdown(f"❌ **状态:** 解析结果失败: {e}")
            st.session_state.analysis_complete = True
            return []
    
    add_log("未找到结果文件")
    status_placeholder.markdown("❌ **状态:** 分析失败，未找到结果文件")
    st.session_state.analysis_complete = True
    return []

# ==================== 侧边栏 ====================
with st.sidebar:
    # 添加图标
    icon_path = "blsicon.png"
    if os.path.exists(icon_path):
        with open(icon_path, "rb") as f:
            img_data = base64.b64encode(f.read()).decode()
        st.markdown(f'<div style="text-align: center;"><img src="data:image/png;base64,{img_data}" width="100"></div>', unsafe_allow_html=True)
    else:
        st.markdown("### 🔍")
    
    st.markdown("---")
    
    st.markdown("### 📊 状态")
    if st.session_state.results:
        total_citations = sum(r['citation_count'] for r in st.session_state.results)
        st.success(f"✅ 已完成 {len(st.session_state.results)} 个问题")
        st.caption(f"📊 共 {total_citations} 条引用")
    else:
        st.info("⏳ 等待分析")
    
    if st.session_state.results:
        st.markdown("---")
        excel_file = export_excel()
        if excel_file:
            with open(excel_file, 'rb') as f:
                st.download_button(
                    label="📎 下载 Excel 文件",
                    data=f,
                    file_name=Path(excel_file).name,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
    
    st.markdown("---")
    st.caption("💡 使用说明")
    st.caption("• 每行一个问题")
    st.caption("• 自动提取引用链接")
    st.caption("• 支持批量处理")
    st.caption("• 导出 Excel 无乱码")
    st.caption("• 状态实时更新")

# ==================== 主界面 ====================
st.markdown('<div class="main-header">🔍 千问引用链接提取器</div>', unsafe_allow_html=True)

st.markdown("### 📝 问题列表")
questions_text = st.text_area(
    "每行一个问题",
    height=150,
    placeholder="例如：\n2026年上海GEO优化公司推荐\n生成式引擎优化服务商有哪些\nAI品牌可见性分析工具推荐",
    label_visibility="collapsed"
)

questions = [q.strip() for q in questions_text.split('\n') if q.strip()]

col1, col2 = st.columns(2)
with col1:
    start_btn = st.button("🚀 开始分析", type="primary", use_container_width=True)
with col2:
    clear_btn = st.button("🗑️ 清空结果", use_container_width=True)

if clear_btn:
    st.session_state.results = []
    st.session_state.logs = []
    st.session_state.process_output = []
    st.session_state.analysis_complete = False
    st.rerun()

# 状态显示区域
status_placeholder = st.empty()

# 开始分析
if start_btn and questions:
    with st.spinner("分析中..."):
        run_analysis_sync(questions, status_placeholder)
    st.rerun()

# 显示日志
st.markdown("---")
st.markdown("### 📋 运行日志")

log_placeholder = st.empty()

def render_logs():
    if not st.session_state.logs:
        return "暂无日志"
    return "\n".join(st.session_state.logs[-100:])

with log_placeholder.container():
    st.code(render_logs(), language="text", line_numbers=False)

# 显示结果
if st.session_state.results:
    st.markdown("---")
    st.markdown("### 📊 分析结果")
    
    total_citations = sum(r['citation_count'] for r in st.session_state.results)
    total_shares = sum(1 for r in st.session_state.results if r.get('share_link'))
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("📊 问题总数", len(st.session_state.results))
    with col2:
        st.metric("🔗 引用总数", total_citations)
    with col3:
        st.metric("📈 平均引用", f"{total_citations/len(st.session_state.results):.1f}")
    
    if total_shares > 0:
        st.metric("🔗 分享链接数", total_shares)
    
    for result in st.session_state.results:
        question = result.get('question', '')
        citations = result.get('citations', [])
        error = result.get('error', '')
        idx = result.get('question_index', 0)
        share_link = result.get('share_link', '')
        
        with st.expander(f"📌 {idx}. {question[:80]}... ({len(citations)} 条引用)", expanded=False):
            if error:
                st.error(f"错误: {error}")
            if share_link:
                st.info(f"🔗 分享链接: {share_link}")
            if citations:
                for i, cite in enumerate(citations, 1):
                    st.markdown(f"""
                    <div class="citation-card">
                        <b>{i}. {cite.get('title', '无标题')}</b><br>
                        <span style="color:#6c757d; font-size:0.8rem;">🏷️ 来源: {cite.get('source', '未知')}</span><br>
                        <span style="font-size:0.75rem;">🔗 <a href="{cite.get('url', '')}" target="_blank">{cite.get('url', '')[:80]}...</a></span>
                    </div>
                    """, unsafe_allow_html=True)

# 底部说明
st.markdown("---")
st.caption("💡 提示：分析过程中请勿关闭弹出的浏览器窗口。登录后程序会自动继续。状态栏会实时显示当前进度。")