# AI Future Leaders + LEAPS Tracker

沿 **AI 长趋势** 提前跟踪可能在未来 2–5 年被重新定价的优质公司，并叠加：

**AI Strategic (40%) · Quality (25%) · Valuation (20%) · LEAPS pricing (15%)**

不是扫「便宜期权」，而是：**趋势 × 质量 × 错杀/未充分定价 × 远期 Call 是否仍趴在 nickels**。

## 数据源

| 层 | 工具 | 费用 |
|----|------|------|
| 基本面 / 52w 高低 | FMP (`FMP_API_KEY`) | 现有 plan |
| 期权链 | yfinance（可选） | 免费 |
| 升级 | Tradier Sandbox | API $0 |

## 快速开始

```bash
cd ~/StateVerge
pip install -r requirements-ai-leaps-tracker.txt

# ★ 列出所有 ≥2 年、ask ≤ $0.05 的期权（Call + Put，每只票全部合约）
PYTHONPATH=. python scripts/ai_leaps_tracker/run_scan_all.py

# 自定义上限 / 标的
PYTHONPATH=. python scripts/ai_leaps_tracker/run_scan_all.py --max-ask 0.05 --min-dte 730 --symbols ADBE,AMD

# 全量日报（四维评分 + 每只票最佳 LEAPS Call）
PYTHONPATH=. python scripts/ai_leaps_tracker/run_daily.py

# 仅 FMP 评分（不拉期权）
PYTHONPATH=. python scripts/ai_leaps_tracker/run_daily.py --no-leaps

# 指定标的
PYTHONPATH=. python scripts/ai_leaps_tracker/run_daily.py --symbols ADBE,AMD,QCOM
```

输出：

- `docs/ai_leaps_tracker/reports/ai_leaps_tracker_YYYY-MM-DD.md`
- `docs/ai_leaps_tracker/reports/ai_leaps_tracker_YYYY-MM-DD.csv`
- `data/ai_leaps_tracker/snapshots/YYYY-MM-DD.json`（本地快照，建议 gitignore）

## 修改标的池

编辑 `scripts/ai_leaps_tracker/watchlist_ai_future_leaders.yaml`：

- 按 6 大 AI 方向分 bucket
- `tier: A|B`、`catalyst` 人工叙事
- `exclude_symbols` 排除过热龙头（如 NVDA）

## 评分说明（简）

- **AI Strategic**：watchlist 分层 + bucket（基础设施 / agents / 医疗等）
- **Quality**：市值、ROE、ROIC、营收 YoY、盈利（FMP）
- **Valuation**：距 52 周高点回撤（「compressed / deeply compressed」）
- **LEAPS**：DTE≥730、Ask≤**$0.05**、默认不限制 OTM；`run_scan_all.py` 列出**全部**命中合约

## 每日工作流建议

1. 跑 `run_daily.py`
2. 看 Markdown 表：**Total 高且 Valuation=compressed** 的优先读 catalyst
3. LEAPS 区核对 OI / ask，避免假报价
4. 每月复审 watchlist：V 型修复的移出，新错杀纳入

## 免责声明

本工具仅作研究与工作流辅助，不构成投资建议。
