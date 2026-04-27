FROM python:3.9-slim

# 作業ディレクトリ
WORKDIR /app

# タイムゾーン設定
RUN apt-get update && apt-get install -y tzdata && \
    ln -snf /usr/share/zoneinfo/Asia/Tokyo /etc/localtime && \
    echo "Asia/Tokyo" > /etc/timezone && \
    rm -rf /var/lib/apt/lists/*

# 依存パッケージのインストール
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ソースコードのコピー
# shared_data/ は本番環境では外部からマウントするためコピー対象外
COPY app.py .
COPY src/ src/
COPY .streamlit/ .streamlit/

# Streamlit のポートを公開
EXPOSE 8502

# 環境変数の設定
ENV PYTHONPATH="/app"
ENV TZ="Asia/Tokyo"

# エントリーポイント
ENTRYPOINT ["python", "-m", "streamlit", "run", "app.py", "--server.port=8502", "--server.address=0.0.0.0"]
