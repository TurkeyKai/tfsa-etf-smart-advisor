# TFSA ETF Smart Advisor (Family, Friends & Quant Multi-Scenario Edition)

[![CI](https://github.com/TurkeyKai/tfsa-etf-smart-advisor/actions/workflows/ci.yml/badge.svg)](https://github.com/TurkeyKai/tfsa-etf-smart-advisor/actions/workflows/ci.yml)
[![Live Web App](https://img.shields.io/badge/Live%20App-Open%20for%20Family%20%26%20Friends-ea580c?style=flat-square)](https://turkeykai.github.io/tfsa-etf-smart-advisor/)
[![Python + FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%2021%20TSX%20ETFs-15803d?style=flat-square)](src/app.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-orange.svg)](LICENSE)

> **Multi-Scenario Canadian TFSA Commission-Free ETF Advisor (English + 中文详解)**  
> Built by **Kai Teng** (University of Toronto — Actuarial Science & Quantitative Finance) so **parents, friends, university students, and quant enthusiasts** can all use the same transparent tool for **21 Canadian TSX Commission-Free ETFs** (`XEQT.TO`, `XGRO.TO`, `XBAL.TO`, `XUS.TO`, `XIC.TO`, `XDIV.TO`, `XEI.TO`, `XBB.TO`, `CMR.TO`, etc.).  
> 专为推荐给**家人、朋友、留学生和量化爱好者**打造的多场景加拿大 TFSA 免佣金 ETF 智能配置与量化轮动系统：打开网页即可按家庭养老、学生定投、免税红利或量化多因子 4 大场景一键换算配置股数，无需安装任何软件；进阶用户也可在本地一键启动 FastAPI 实盘行情与新闻情感终端。

---

## 4 Built-In Real-Life Scenarios | 4 大真实生活使用场景

1. **🏠 Family Steady & Retirement (爸妈稳健养老)**: Emphasizes low volatility, balanced 60/40 core (`XBAL.TO`), Canadian quality dividends (`XDIV.TO`), investment-grade bonds (`XBB.TO`), and cash buffer (`CMR.TO`).
2. **🎓 Friends & Student Monthly DCA (朋友/学生月定投)**: Simple set-and-forget global growth (`XEQT.TO`, `XUS.TO`, `XIC.TO`, `XSB.TO`) for monthly paycheck or annual `C$7,000` TFSA contributions.
3. **🇨🇦 Canadian Tax-Free Income (加拿大 TFSA 免税红利)**: Maximizes 0% withholding-tax Canadian dividends & REITs (`XEI.TO`, `XDIV.TO`, `XRE.TO`, `XCB.TO`) and calculates your **Estimated Annual Tax-Free Dividend (C$/yr)**.
4. **📊 Quant Multi-Factor Alpha Rotation (量化多因子进阶轮动)**: Dynamically selects the Top-4 ETFs from our 6-pillar cross-sectional alpha engine (Momentum, Trend, Volatility Risk, Mean Reversion, Volume Flow & Macro News Sentiment).

---

## Two Ways to Use | 两种使用方式

### Option A: Share with Friends & Family (Zero Install / 手机浏览器直接打开)
Open the warm-toned bilingual web app directly:  
👉 **https://turkeykai.github.io/tfsa-etf-smart-advisor/**

### Option B: Run the Full Live FastAPI Backend on Mac (本地一键拉取实时行情与新闻)
```bash
pip install -r requirements.txt
uvicorn src.app:app --host 127.0.0.1 --port 8868
# Or on macOS, simply double-click: 启动量化分析看板.command
```

> **Disclaimer**: For educational and quantitative research purposes only — not personalized financial advice.
