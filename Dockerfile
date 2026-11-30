FROM python:3.12-slim
WORKDIR /app
COPY proxy_fly.py .
EXPOSE 8080
CMD ["python", "proxy_fly.py"]
