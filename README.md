# Wine Log

スマホブラウザから使えるワイン記録・分析Webアプリ。Claude API（claude-sonnet-4-5）でテイスティングノート・ペアリング提案・ワイン概要・投資観点コメントを自動生成する。ラベル写真を撮ればClaude Visionが自動で項目を補完する。

## 主な機能

- テキスト入力＋ラベル写真アップロード（Claude Visionで自動補完）
- 通常入力＝詳細分析、`！`で始まる入力＝簡易分析
- Claude APIで4項目生成（テイスティングノート / ペアリング / 概要 / 投資観点）
- 一覧（新しい順・評価順）、検索（名前・産地・生産者・日付）
- 詳細表示・編集・削除、10点満点の評価
- 統計ダッシュボード（総本数・平均評価・産地分布・品種分布・月別推移）
- ダークモード対応、スマホ縦持ち最適化

## 技術スタック

- バックエンド: Python 3.12 / FastAPI / Uvicorn
- フロントエンド: HTML + Tailwind CSS (CDN) / Vanilla JS（シングルページ）
- DB: SQLite
- AI: Anthropic Python SDK (`claude-sonnet-4-5`)
- デプロイ: Render free tier + 永続ディスク（`/data`）

## ローカル開発

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-xxxx
export WINE_DB_PATH=./wines.db
export WINE_UPLOAD_DIR=./uploads
uvicorn app.main:app --reload --port 8000
```

ブラウザで http://localhost:8000 を開く。

## Renderへのデプロイ

1. **GitHubにpush**：このリポジトリをGitHubにpushする（`render.yaml` がルートにある前提）。
2. **Renderで新規サービス作成**：
   - Render ダッシュボード → **New** → **Blueprint**
   - 対象のGitHubリポジトリを選択
   - `render.yaml` が自動検出される → **Apply**
3. **環境変数 `ANTHROPIC_API_KEY` を設定**：
   - Blueprint作成時に入力を求められる。または作成後に Service → **Environment** から設定。
   - Anthropic Console（`https://console.anthropic.com/`）で発行したAPIキーを入れる。
4. **永続ディスク**：`render.yaml` の `disk` セクションで1GBの永続ディスクが `/data` にマウントされる。SQLite (`/data/wines.db`) とアップロード画像 (`/data/uploads`) はここに保存されるため、デプロイし直してもデータは保持される。
5. **デプロイ完了**：数分後に `https://wine-log-xxxx.onrender.com` が有効になる。スマホブラウザでアクセスし、ホーム画面に追加するとアプリ風に使える。

### 手動デプロイする場合（Blueprintを使わない）

Render で **New → Web Service** を選び、以下を指定：

| 項目 | 値 |
|---|---|
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/healthz` |
| Environment Variables | `ANTHROPIC_API_KEY`, `WINE_DB_PATH=/data/wines.db`, `WINE_UPLOAD_DIR=/data/uploads` |
| Disk | 1GB mounted at `/data` |

### Free枠の注意

- Render freeは15分無アクセスでスリープ。初回アクセスで数十秒の起動遅延あり。
- 永続ディスクはFreeプランでも利用可能だが、サービス停止中もストレージ課金対象になる場合があるので料金を確認すること。

## APIエンドポイント

| Method | Path | 用途 |
|---|---|---|
| GET  | `/api/wines` | 一覧（`?q=&sort=date|rating`） |
| POST | `/api/wines` | 新規作成（multipart/form-data, Claude分析を生成して保存） |
| GET  | `/api/wines/{id}` | 詳細取得 |
| PUT  | `/api/wines/{id}` | 更新（JSON） |
| DELETE | `/api/wines/{id}` | 削除 |
| POST | `/api/wines/analyze-label` | ラベル画像からClaude Visionで項目抽出 |
| GET  | `/api/wines/stats` | 統計 |
| GET  | `/healthz` | ヘルスチェック |

## ディレクトリ構成

```
wine/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI ルーティング
│   ├── db.py             # SQLite 初期化・接続
│   └── claude_client.py  # Anthropic SDK ラッパ
├── static/
│   ├── index.html        # SPA
│   └── app.js            # フロントエンドロジック
├── requirements.txt
├── render.yaml
└── README.md
```
