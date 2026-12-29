# TFSA ETF Smart Advisor (Family, Friends & Quant Multi-Scenario Edition)

[![CI](https://github.com/TurkeyKai/tfsa-etf-smart-advisor/actions/workflows/ci.yml/badge.svg)](https://github.com/TurkeyKai/tfsa-etf-smart-advisor/actions/workflows/ci.yml)
[![Live Web App](https://img.shields.io/badge/Live%20App-Open%20for%20Family%20%26%20Friends-ea580c?style=flat-square)](https://turkeykai.github.io/tfsa-etf-smart-advisor/)
[![Python + FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%2021%20TSX%20ETFs-15803d?style=flat-square)](src/app.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-orange.svg)](LICENSE)

> **Multi-Scenario Canadian TFSA Commission-Free ETF Advisor (English + 中文详解)**  
> Built by **Kai Teng** (University of Toronto — Actuarial Science & Quantitative Finance) so **parents, friends, university students, and quant enthusiasts** can all use the same transparent tool for **21 Canadian TSX Commission-Free ETFs** (`XEQT.TO`, `XGRO.TO`, `XBAL.TO`, `XUS.TO`, `XIC.TO`, `XDIV.TO`, `XEI.TO`, `XBB.TO`, `CMR.TO`, etc.).  
> 专为推荐给**家人、朋友、留学生和量化爱好者**打造的多场景加拿大 TFSA 免佣金 ETF 智能配置与量化轮动系统：打开网页即可按家庭养老、学生定投、免税红利或量化多因子 4 大场景一键换算配置股数，无需安装任何软件；进阶用户也可在本地一键启动 FastAPI 实盘行情与新闻情感终端。

---

## 1. 4 Built-In Real-Life Scenarios | 4 大真实生活使用场景

| Scenario | Best For | Core ETFs | Goal |
| :--- | :--- | :--- | :--- |
| **🏠 Family Steady** | Parents / conservative savers | `XBAL.TO`, `XDIV.TO`, `XBB.TO`, `CMR.TO` | Low drawdown, steady balanced compounding & cash cushion |
| **🎓 Student Monthly DCA** | Friends / UofT students (`C$7,000/yr` TFSA) | `XEQT.TO`, `XUS.TO`, `XIC.TO`, `XSB.TO` | Zero-fuss global equity growth via monthly contributions |
| **🇨🇦 Tax-Free Dividend** | Canadian TFSA income seekers | `XEI.TO`, `XDIV.TO`, `XRE.TO`, `XCB.TO` | Maximize 0% withholding-tax Canadian dividends & estimate annual `C$/yr` payout |
| **📊 Quant 6-Factor Pro** | Quant & finance enthusiasts | Dynamic Top-4 from all 21 TSX ETFs | Cross-sectional Momentum, Trend, Vol Risk, Mean Reversion, Volume Flow & News Sentiment |

---

## 2. Step-by-Step Guide for Family, Friends & Developers | 分步上手指南

### Path A: Zero-Install Web App (推荐给家人和朋友 — 手机/电脑直接打开)
1. **Step 1**: Open **https://turkeykai.github.io/tfsa-etf-smart-advisor/** in Safari, Chrome, or WeChat browser.
2. **Step 2**: Choose your **Life Scenario** (`爸妈稳健养老` / `朋友学生月定投` / `TFSA 免税红利` / `量化多因子进阶`).
3. **Step 3**: Type your TFSA budget in CAD (e.g., `C$7,000` annual room or `C$500` monthly paycheck) — the planner instantly outputs exact **suggested share counts, weights, MER fees, and estimated annual tax-free dividends**.
4. **Step 4**: Switch freely between **中文 / English** at the top right.

### Path B: Run the Live FastAPI Backend on Mac/Linux (本地拉取实时行情与新闻)
1. **Step 1 — Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
2. **Step 2 — Launch FastAPI Server**:
   ```bash
   uvicorn src.app:app --host 127.0.0.1 --port 8868
   # macOS shortcut: simply double-click 启动量化分析看板.command
   ```
3. **Step 3 — Run Automated Verification Suite (`9/9`)**:
   ```bash
   python3 -m unittest discover -s tests -v
   ```

### Path C: Private Local LM Studio TFSA Copilot (零依赖本地 AI 理财解说)
Run the zero-dependency CLI (`src/lm_studio_advisor.py`) to compute exact CAD allocations + US withholding-tax awareness and optionally query your local **LM Studio** (`http://localhost:1234/v1`) server (auto-falls back offline):
```bash
python3 src/lm_studio_advisor.py --scenario student --budget 7000 --lm-studio --lm-studio-url http://localhost:1234/v1
```

---

## 3. Project Structure & Disclaimer | 目录结构与免责声明
- `docs/index.html` & `docs/dashboard_state.json`: Static GitHub Pages bilingual web app & precomputed 21-ETF snapshot.
- `src/`: Live FastAPI server (`app.py`), data/news fetchers, 6-pillar cross-sectional factor engine (`factors.py`, `signal_engine.py`), and rotation backtest pipeline.
- `config/universe.yaml`: Full 21 commission-free TSX ETF metadata & risk tiers.
- **Disclaimer**: For educational and quantitative research purposes only — not personalized financial advice.
