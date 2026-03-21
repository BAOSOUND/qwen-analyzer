"""
命令行版本 - 供 Streamlit 调用
支持 Streamlit Cloud 自动安装浏览器和 cookie 登录
"""

import sys
import os
import json
import subprocess
from pathlib import Path

# ==================== Streamlit Cloud 环境检测 ====================
def is_streamlit_cloud():
    """检测是否在 Streamlit Cloud 环境"""
    return os.environ.get('STREAMLIT_CLOUD') or os.environ.get('STREAMLIT_RUNNING') or os.environ.get('IS_STREAMLIT_CLOUD')

# 在 Streamlit Cloud 上自动安装 Playwright 浏览器
if is_streamlit_cloud():
    print("=" * 60)
    print("检测到 Streamlit Cloud 环境，正在安装 Playwright 浏览器...")
    print("=" * 60)
    
    # 设置正确的浏览器路径
    browser_path = '/home/appuser/.cache/ms-playwright'
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = browser_path
    
    try:
        # 升级 playwright
        subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "playwright"], 
                      capture_output=False, check=False)
        
        # 安装 chromium 浏览器
        print("正在安装 Chromium 浏览器...")
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"], 
            capture_output=False,
            check=False
        )
        
        # 验证安装
        chrome_path = os.path.join(browser_path, 'chromium-1208', 'chrome-linux', 'chrome')
        if os.path.exists(chrome_path):
            print(f"✅ Chromium 浏览器安装成功")
        else:
            print(f"⚠️ 尝试查找浏览器...")
            
        print("✅ Playwright 准备完成")
    except Exception as e:
        print(f"⚠️ Playwright 安装失败: {e}")
    
    print(f"PLAYWRIGHT_BROWSERS_PATH = {os.environ.get('PLAYWRIGHT_BROWSERS_PATH')}")

# 导入核心模块
try:
    from qianwen_core_sync import QianwenAnalyzer
    print("✅ 核心模块导入成功")
except Exception as e:
    print(f"❌ 核心模块导入失败: {e}")
    sys.exit(1)

def main():
    """主函数"""
    print("=" * 60)
    print("千问分析器 - 命令行版本")
    print("=" * 60)
    
    if len(sys.argv) < 2:
        print("用法: python run_qianwen_cli.py <questions_file>")
        return
    
    question_file = Path(sys.argv[1])
    if not question_file.exists():
        print(f"❌ 文件不存在: {question_file}")
        return
    
    # 读取问题
    try:
        with open(question_file, 'r', encoding='utf-8') as f:
            questions = [line.strip() for line in f if line.strip()]
        print(f"📝 读取到 {len(questions)} 个问题")
    except Exception as e:
        print(f"❌ 读取文件失败: {e}")
        return
    
    if not questions:
        print("⚠️ 没有问题需要分析")
        return
    
    # 创建分析器
    headless_mode = is_streamlit_cloud()
    print(f"🔧 浏览器模式: {'无头模式' if headless_mode else '有头模式'}")
    print(f"🌐 环境: {'Streamlit Cloud' if headless_mode else '本地'}")
    
    analyzer = QianwenAnalyzer(headless=headless_mode)
    
    try:
        print("🚀 启动浏览器...")
        analyzer.start()
        print("✅ 浏览器启动成功")
        
        print("🔐 检查登录状态...")
        if analyzer.wait_for_login():
            print("✅ 登录成功")
        else:
            print("❌ 登录失败")
            return
        
        print("📊 开始分析...")
        results = analyzer.batch_analyze(questions)
        
        # 保存结果
        result_file = Path("temp_results.json")
        print(f"💾 保存结果到 {result_file}")
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        print(f"✅ 分析完成！共 {len(results)} 个结果")
        
        total_citations = sum(r['citation_count'] for r in results)
        print(f"📊 总引用数: {total_citations}")
        
        analyzer.close()
        
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        
        error_file = Path("temp_error.log")
        with open(error_file, 'w', encoding='utf-8') as f:
            traceback.print_exc(file=f)
        print(f"⚠️ 错误详情已保存到 {error_file}")

if __name__ == "__main__":
    main()