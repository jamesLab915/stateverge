# 账单邮件投放箱（自动记账）

把订阅 / 收据 / 发票邮件导出为 `.eml`，**直接拖进本目录**。

每天 23:30 的 `com.stateverge.tracking.autorefresh` 会自动：

1. 解析本目录下所有 `*.eml`
2. 写入 `docs/tracking/email_subscription_log.csv`
3. 有金额的行同步进 `docs/tracking/irs_expense_log.csv`
4. 把已处理邮件移到 `processed/`

也可立刻手动跑：

```bash
cd ~/StateVerge
python3 scripts/tracking/import_billing_dropbox.py
```

## 从 Gmail 导出（推荐）

1. Gmail 搜索：`subject:(receipt OR invoice OR payment OR subscription OR billing OR renewal) newer_than:1y`
2. 打开每封 → 右上角 ⋮ → **下载邮件**（或用 [Google Takeout](https://takeout.google.com) 导出 Mail）
3. 把 `.eml` 拖进本文件夹

## 从 Apple Mail 导出

选中邮件 → **文件 → 存储为…** → 格式选 **原始邮件 (.eml)** → 存到本目录。

> 本机 Mail 目前只有 iCloud 账号且未搜到账单信；若你主要用 Gmail 网页版，请用上面 Gmail 步骤。
