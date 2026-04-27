FROM python:3.9-slim

# 作業ディレクトリ
WORKDIR /app

# 必要なパッケージ（tzdata）をインストールし、タイムゾーンをAsia/Tokyoに設定
RUN apt-get update && apt-get install -y tzdata && \
    ln -snf /usr/share/zoneinfo/Asia/Tokyo /etc/localtime && \
    echo "Asia/Tokyo" > /etc/timezone && \
    rm -rf /var/lib/apt/lists/*

# 依存パッケージのインストール
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ソースコードのコピー
# data/ や config/ は本番環境では外部からマウントするためコピー対象外
COPY app.py .
COPY src/ src/

# Streamlitのポートを公開
EXPOSE 8501

# 環境変数の設定
ENV PYTHONPATH="/app"
ENV TZ="Asia/Tokyo"

# Streamlitのデフォルト設定やコマンド
ENTRYPOINT ["python", "-m", "streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
