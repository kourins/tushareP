# yukizou

**AI財務分析エンジン**

market-base が出力した分析データをもとに、AI（Deepseek / Gemini）による
財務コメント・スコアリングを自動生成する。

---

## 役割

- `market-base/data/analysis/{symbol}/` の JSON を読み込み
- AI による財務分析コメント・スコアを生成
- `data/analysis/{symbol}/ai.json` に書き込む

## 必要なキー

| キー | 用途 |
|---|---|
| `DEEPSEEK_API_KEY` | Deepseek AI API |
| `GEMINI_API_KEY` | Google Gemini API |
| `PIPELINE_DATA_PATH` | market-base の data/analysis/ への絶対パス |

## セットアップ

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# .env に各APIキーと PIPELINE_DATA_PATH を設定
```

## 実行

```bash
# 全銘柄を分析
python run.py all

# 特定銘柄のみ
python run.py 600519.SH

# 複数銘柄
python run.py 600519.SH 601899.SH
```

## 出力先

```
${PIPELINE_DATA_PATH}/{symbol}/ai.json  ← market-base の analysis/ に直接書き込む
```
