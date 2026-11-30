FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg git curl build-essential libgl1 libglib2.0-0 libsm6 libxext6 libxrender1 fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/clipforge
COPY requirements.txt .
RUN pip install -r requirements.txt
# Install the upstream MIT-licensed AutoClip engine. Pin a commit/tag before production releases for reproducibility.
RUN pip install "git+https://github.com/artbyjazi/autoclip.git"
COPY app ./app
RUN mkdir -p /data
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
