"""
千问核心自动化模块 - 同步版本
"""

import time
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict
import sys
import io
import os

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

def is_streamlit_cloud():
    return os.environ.get('STREAMLIT_CLOUD') or os.environ.get('STREAMLIT_RUNNING')

from playwright.sync_api import sync_playwright

class QianwenAnalyzer:
    def __init__(self, headless: bool = False):
        self.headless = headless
        self.playwright = None
        self.context = None
        self.page = None
        self.citation_list = []
        self.question_count = 0
        self.is_streamlit_cloud = is_streamlit_cloud()
        
    def start(self):
        print("[启动] 启动浏览器...")
        self.playwright = sync_playwright().start()
        
        browser_data = Path.cwd() / "browser_data"
        browser_data.mkdir(exist_ok=True)
        
        launch_args = ['--no-sandbox', '--disable-dev-shm-usage']
        
        try:
            self.context = self.playwright.chromium.launch_persistent_context(
                str(browser_data),
                headless=self.headless,
                args=launch_args,
                no_viewport=True,
                timeout=60000
            )
        except Exception as e:
            print(f"[错误] 浏览器启动失败: {e}")
            raise
        
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.page.set_default_timeout(60000)
        print("[成功] 浏览器启动成功")
        return self
    
    def wait_for_login(self):
        print("[登录] 加载千问页面...")
        
        for attempt in range(3):
            try:
                self.page.goto('https://www.qianwen.com/', timeout=60000)
                print("[成功] 页面加载成功")
                break
            except Exception as e:
                print(f"[警告] 页面加载失败 ({attempt + 1}/3): {e}")
                if attempt < 2:
                    time.sleep(3)
                else:
                    return False
        
        try:
            self.page.wait_for_selector('div[contenteditable="true"]', timeout=5000)
            print("[成功] 检测到已登录状态")
            return True
        except:
            pass
        
        if self.is_streamlit_cloud:
            print("\n⚠️ Streamlit Cloud 环境无法手动登录")
            print("请确保 browser_data 包含有效的登录 cookie")
            return False
        
        print("\n" + "="*60)
        print("[提示] 请手动登录千问账号")
        print("登录后按回车继续")
        print("="*60 + "\n")
        input("按回车键继续...")
        
        try:
            self.page.wait_for_selector('div[contenteditable="true"]', timeout=10000)
            print("[成功] 登录验证成功")
            return True
        except:
            print("[错误] 未检测到输入框")
            return False
    
    def new_conversation(self):
        print("[对话] 开启新对话...")
        result = self.page.evaluate('''
            () => {
                const btns = document.querySelectorAll('button');
                for (let btn of btns) {
                    if (btn.textContent && btn.textContent.includes('新对话')) {
                        btn.click();
                        return true;
                    }
                }
                return false;
            }
        ''')
        
        if result:
            print("[成功] 新对话已开启")
            time.sleep(2)
        else:
            print("[警告] 未找到新对话按钮，刷新页面")
            self.page.reload()
            time.sleep(3)
    
    def wait_for_answer_complete(self):
        print("[等待] 等待回答生成...")
        
        try:
            self.page.wait_for_selector('button:has-text("停止生成")', timeout=15000)
            print("[检测] 检测到开始生成")
            self.page.wait_for_selector('button:has-text("停止生成")', state='hidden', timeout=60000)
            print("[成功] 生成完成")
        except:
            print("[等待] 使用备用等待...")
            prev_length = 0
            for i in range(30):
                answers = self.page.query_selector_all('.markdown-pc-special-class, .answerItem-sQ6QT6')
                if answers:
                    text = answers[-1].text_content() or ""
                    current_length = len(text.strip())
                    if current_length > 0 and current_length == prev_length and current_length > 100:
                        print("[成功] 回答稳定")
                        break
                    prev_length = current_length
                time.sleep(1)
        
        time.sleep(2)
    
    def extract_citations(self):
        print("[提取] 提取引用...")
        
        clicked = self.page.evaluate('''
            () => {
                let btn = document.querySelector('.search-content-iMifAk');
                if (!btn) {
                    const els = document.querySelectorAll('div, span');
                    for (let el of els) {
                        if (el.textContent && el.textContent.includes('篇来源')) {
                            btn = el.closest('div, span');
                            break;
                        }
                    }
                }
                if (btn) { btn.click(); return true; }
                return false;
            }
        ''')
        if clicked:
            print("[点击] 点击来源按钮")
            time.sleep(1.5)
        
        try:
            self.page.wait_for_selector('.deep-think-source-tyxrYL', timeout=5000)
            print("[成功] 引用区域已加载")
        except:
            print("[警告] 引用区域未出现")
        
        self.page.evaluate('document.querySelector(".deep-think-source-tyxrYL")?.scrollIntoView()')
        time.sleep(0.5)
        
        citations = self.page.evaluate('''
            () => {
                const results = [];
                const container = document.querySelector('.deep-think-source-tyxrYL');
                if (!container) return results;
                
                container.querySelectorAll('.source-item-mqZd08').forEach(item => {
                    const title = item.querySelector('.title-TP9iyp')?.textContent?.trim() || '';
                    let url = '';
                    const extra = item.getAttribute('data-click-extra');
                    if (extra) {
                        try { url = JSON.parse(extra).ref_url || ''; } catch(e) {}
                    }
                    const source = item.querySelector('.name-o0jtvK')?.textContent?.trim() || '';
                    const summary = item.querySelector('.content-SeJpex')?.textContent?.trim() || '';
                    const seq = item.querySelector('.index-Wqr8au')?.textContent?.trim() || '';
                    if (title || url) results.push({ seq, title, url, source, summary: summary.substring(0,200) });
                });
                return results;
            }
        ''')
        
        print(f"[结果] 提取到 {len(citations)} 条引用")
        return citations
    
    def analyze_question(self, question: str) -> Dict:
        print(f"\n[分析] 处理第 {self.question_count+1} 个问题: {question}")
        
        try:
            self.new_conversation()
            input_box = self.page.wait_for_selector('div[contenteditable="true"]', timeout=10000)
            input_box.click()
            input_box.fill(question)
            input_box.press('Enter')
            print("[发送] 问题已发送")
            
            self.wait_for_answer_complete()
            citations = self.extract_citations()
            self.question_count += 1
            
            return {
                "question": question,
                "citations": citations,
                "citation_count": len(citations),
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            print(f"[错误] 处理失败: {e}")
            return {
                "question": question,
                "citations": [],
                "citation_count": 0,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def batch_analyze(self, questions: List[str]) -> List[Dict]:
        results = []
        if not self.wait_for_login():
            return results
        
        print(f"\n[开始] 开始分析 {len(questions)} 个问题...")
        for i, q in enumerate(questions):
            print(f"\n--- 进度 {i+1}/{len(questions)} ---")
            results.append(self.analyze_question(q))
            if i < len(questions) - 1:
                time.sleep(3)
        
        print(f"\n[完成] 共处理 {len(questions)} 个问题")
        return results
    
    def close(self):
        if self.context:
            self.context.close()
        if self.playwright:
            self.playwright.stop()
        print("[关闭] 浏览器已关闭")