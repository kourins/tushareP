FROM python:3.9-slim

# 作業ディレクトリ
WORKDIR /app

# 必要なパッケージ（tzdata）をインストールし、タイムゾーンをAsia/Tokyoに設定（ログ出力の時刻ズレ防止）
RUN apt-get update && apt-get install -y tzdata && \
    ln -snf /usr/share/zoneinfo/Asia/Tokyo /etc/localtime && \
    echo "Asia/Tokyo" > /etc/timezone && \
    rm -rf /var/lib/apt/lists/*

# 依存パッケージのインストール
# ※キャッシュを残さないようにしてイメージサイズを削減
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ソースコードのコピー
# data/ や config/ は本番環境では外部からマウントするため、ここではコピー対象外にします。
COPY manage.py .
COPY src/ src/

# 環境変数の設定 (Pythonにプロジェクトルートの場所を教える)
ENV PYTHONPATH="/app"
ENV TZ="Asia/Tokyo"

# デフォルトのエントリーポイント（manage.py を実行する）
ENTRYPOINT ["python", "manage.py"]
