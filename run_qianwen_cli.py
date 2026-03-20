"""
命令行版本 - 供 Streamlit 调用
"""

import sys
import json
from pathlib import Path
from qianwen_core_sync import QianwenAnalyzer

def main():
    if len(sys.argv) < 2:
        print("用法: python run_qianwen_cli.py <questions_file>")
        return
    
    question_file = Path(sys.argv[1])
    if not question_file.exists():
        print(f"文件不存在: {question_file}")
        return
    
    with open(question_file, 'r', encoding='utf-8') as f:
        questions = [line.strip() for line in f if line.strip()]
    
    print(f"开始分析 {len(questions)} 个问题...")
    
    analyzer = QianwenAnalyzer(headless=False)
    try:
        analyzer.start()
        
        if analyzer.wait_for_login():
            results = analyzer.batch_analyze(questions)
            
            with open("temp_results.json", 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            
            print("分析完成！")
        else:
            print("登录失败")
        
        analyzer.close()
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()