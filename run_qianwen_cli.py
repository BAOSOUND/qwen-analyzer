"""
命令行版本 - 供 Streamlit 调用
"""

import sys
import json
from pathlib import Path
from qianwen_core_sync import QianwenAnalyzer

def main():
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
    analyzer = QianwenAnalyzer(headless=False)
    
    try:
        print("🚀 启动浏览器...")
        analyzer.start()
        print("✅ 浏览器启动成功")
        
        print("🔐 检查登录状态...")
        if not analyzer.wait_for_login():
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

if __name__ == "__main__":
    main()