"""
千问核心自动化模块 - 同步版本
支持 Streamlit Cloud 部署，支持 cookie 自动登录
"""

import time
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict
import sys
import io
import os

# 设置编码
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Streamlit Cloud 环境检测
def is_streamlit_cloud():
    """检测是否在 Streamlit Cloud 环境"""
    return os.environ.get('STREAMLIT_CLOUD') or os.environ.get('STREAMLIT_RUNNING') or os.environ.get('IS_STREAMLIT_CLOUD')

# 设置 Playwright 浏览器路径
if is_streamlit_cloud():
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = '/home/appuser/.cache/ms-playwright'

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
        """启动浏览器"""
        print("[启动] 启动浏览器...")
        self.playwright = sync_playwright().start()
        
        # 浏览器数据目录
        browser_data = Path.cwd() / "browser_data"
        browser_data.mkdir(exist_ok=True)
        
        # 启动参数
        launch_args = [
            '--no-sandbox',
            '--disable-dev-shm-usage',
            '--disable-gpu',
            '--disable-setuid-sandbox'
        ]
        
        # 云端添加更多参数
        if self.is_streamlit_cloud:
            launch_args.extend([
                '--disable-web-security',
                '--disable-features=IsolateOrigins,site-per-process',
                '--disable-blink-features=AutomationControlled'
            ])
        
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
        """等待用户手动登录或使用已保存的 cookie"""
        print("[登录] 加载千问页面...")
        
        # 尝试加载页面（最多3次）
        max_retries = 3
        for attempt in range(max_retries):
            try:
                self.page.goto('https://www.qianwen.com/', timeout=60000)
                print("[成功] 页面加载成功")
                break
            except Exception as e:
                print(f"[警告] 页面加载失败 ({attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(3)
                else:
                    print("[错误] 无法加载页面")
                    return False
        
        # 检查是否已有登录状态（使用 cookie 自动登录）
        try:
            self.page.wait_for_selector('div[contenteditable="true"]', timeout=5000)
            print("[成功] 检测到已登录状态（使用 cookie）")
            return True
        except:
            pass
        
        # 如果没有登录状态，检查是否是云端环境
        if self.is_streamlit_cloud:
            print("\n" + "="*60)
            print("⚠️ Streamlit Cloud 环境无法手动登录")
            print("请确保 browser_data 目录包含有效的登录 cookie")
            print("="*60)
            return False
        
        # 本地环境等待手动登录
        print("\n" + "="*60)
        print("[提示] 浏览器已打开，请手动完成登录")
        print("登录步骤：")
        print("1. 点击「其他登录方式」")
        print("2. 选择「淘宝」")
        print("3. 输入淘宝账号密码")
        print("4. 点击「确认授权」")
        print("\n[提示] 登录成功后，在输入框随便输入一些文字")
        print("📌 然后回到这里按回车键继续")
        print("="*60 + "\n")
        
        input("按回车键继续...")
        
        # 验证登录状态
        try:
            self.page.wait_for_selector('div[contenteditable="true"]', timeout=10000)
            print("[成功] 登录验证成功")
            return True
        except:
            print("[错误] 未检测到输入框")
            return False
    
    def new_conversation(self):
        """开启新对话"""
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
            self.page.wait_for_selector('div[contenteditable="true"]', timeout=5000)
        else:
            print("[警告] 未找到新对话按钮，刷新页面")
            self.page.reload()
            time.sleep(3)
    
    def wait_for_answer_complete(self):
        """等待回答完成"""
        print("[等待] 等待回答生成...")
        
        try:
            self.page.wait_for_selector('button:has-text("停止生成")', timeout=15000)
            print("[检测] 检测到开始生成")
            self.page.wait_for_selector('button:has-text("停止生成")', state='hidden', timeout=60000)
            print("[成功] 检测到生成完成")
        except Exception as e:
            print(f"[警告] 等待按钮超时: {e}")
            print("[等待] 使用备用等待方法...")
            
            prev_length = 0
            stable_count = 0
            
            for i in range(30):
                answers = self.page.query_selector_all('.markdown-pc-special-class, .answerItem-sQ6QT6')
                if answers:
                    last_answer = answers[-1]
                    text = last_answer.text_content() or ""
                    current_length = len(text.strip())
                    
                    if current_length > 0:
                        if current_length == prev_length and current_length > 100:
                            stable_count += 1
                            if stable_count >= 3:
                                print("[成功] 回答内容已稳定")
                                break
                        else:
                            stable_count = 0
                        prev_length = current_length
                        print(f"[进度] 当前回答长度: {current_length}")
                
                time.sleep(1)
        
        time.sleep(2)
    
    def extract_citations(self):
        """提取卡片引用"""
        print("[提取] 提取引用...")
        
        # 点击"篇来源"按钮
        clicked = self.page.evaluate('''
            () => {
                let sourceBtn = document.querySelector('.search-content-iMifAk');
                if (!sourceBtn) {
                    const allElements = document.querySelectorAll('div, span');
                    for (let el of allElements) {
                        if (el.textContent && el.textContent.includes('篇来源')) {
                            sourceBtn = el.closest('div, span');
                            break;
                        }
                    }
                }
                if (sourceBtn) {
                    sourceBtn.click();
                    return true;
                }
                return false;
            }
        ''')
        
        if clicked:
            print("[点击] 点击来源按钮，等待展开...")
            time.sleep(1.5)
        else:
            print("[提示] 未找到来源按钮")
        
        try:
            self.page.wait_for_selector('.deep-think-source-tyxrYL', timeout=5000)
            print("[成功] 引用区域已加载")
        except:
            print("[警告] 引用区域未出现")
        
        self.page.evaluate('''
            const container = document.querySelector('.deep-think-source-tyxrYL');
            if (container) container.scrollIntoView({behavior: 'smooth', block: 'center'});
        ''')
        time.sleep(0.5)
        
        citations = self.page.evaluate('''
            () => {
                const results = [];
                const container = document.querySelector('.deep-think-source-tyxrYL');
                if (!container) return results;
                
                const items = container.querySelectorAll('.source-item-mqZd08');
                items.forEach(item => {
                    const titleDiv = item.querySelector('.title-TP9iyp');
                    const title = titleDiv ? titleDiv.textContent.trim() : '';
                    
                    let url = '';
                    const clickExtra = item.getAttribute('data-click-extra');
                    if (clickExtra) {
                        try {
                            const extraData = JSON.parse(clickExtra);
                            url = extraData.ref_url || '';
                        } catch(e) {}
                    }
                    
                    const sourceDiv = item.querySelector('.name-o0jtvK');
                    const source = sourceDiv ? sourceDiv.textContent.trim() : '';
                    
                    const contentDiv = item.querySelector('.content-SeJpex');
                    const summary = contentDiv ? contentDiv.textContent.trim() : '';
                    
                    const indexDiv = item.querySelector('.index-Wqr8au');
                    const seq = indexDiv ? indexDiv.textContent.trim() : '';
                    
                    if (title || url) {
                        results.push({
                            seq: seq,
                            title: title,
                            url: url,
                            source: source,
                            summary: summary.substring(0, 200)
                        });
                    }
                });
                return results;
            }
        ''')
        
        print(f"[结果] 提取到 {len(citations)} 条引用")
        self.citation_list = citations
        return citations
    
    def analyze_question(self, question: str) -> Dict:
        """分析单个问题"""
        print(f"\n[分析] 处理第 {self.question_count+1} 个问题: {question}")
        
        self.citation_list = []
        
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
        """批量分析"""
        results = []
        if not self.wait_for_login():
            print("[错误] 登录失败")
            return results
        
        print(f"\n[开始] 开始分析 {len(questions)} 个问题...")
        for i, q in enumerate(questions):
            print(f"\n--- 进度 {i+1}/{len(questions)} ---")
            result = self.analyze_question(q)
            results.append(result)
            if i < len(questions) - 1:
                print("[等待] 等待3秒...")
                time.sleep(3)
        
        print(f"\n[完成] 全部完成！共处理 {len(questions)} 个问题")
        return results
    
    def close(self):
        """关闭浏览器"""
        if self.context:
            self.context.close()
        if self.playwright:
            self.playwright.stop()
        print("[关闭] 浏览器已关闭")