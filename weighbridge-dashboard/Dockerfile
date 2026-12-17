FROM python:3.12-slim
WORKDIR /app
# Optional DB drivers - uncomment the one you need:
# RUN apt-get update && apt-get install -y --no-install-recommends unixodbc && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir pyodbc
# RUN pip install --no-cache-dir pymysql
# RUN pip install --no-cache-dir psycopg2-binary
COPY . .
# demo data (only used when WB_SOURCE=sqlite)
RUN useradd -r dashboard && python seed_demo_data.py && chown -R dashboard /app
USER dashboard
EXPOSE 8050
HEALTHCHECK --interval=60s --timeout=10s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8050/api/health')"
CMD ["python", "server.py"]
