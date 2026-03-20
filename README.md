# 千问分析器 (Qianwen Analyzer)

自动化分析千问回答中的引用链接和分享链接的工具。

## ✨ 功能特点

- 自动打开浏览器，手动登录（安全可靠）
- 批量处理多个问题
- 自动捕获回答中的卡片引用（标题、URL、来源、摘要）
- 自动获取分享链接
- 保存结果为JSON格式
- 支持登录状态持久化（第二次免登录）

## 📦 安装

1. 安装依赖：
```bash
pip install -r requirements.txt
playwright install chromium