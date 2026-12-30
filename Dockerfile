FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1
WORKDIR /srv
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-stack.txt
ARG VISION=0
RUN if [ "$VISION" = "1" ]; then pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir "transformers>=4.52,<5"; fi
COPY app app
RUN useradd -u 10001 -m rg && mkdir /srv/data && chown rg /srv/data
USER rg
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
