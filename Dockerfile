FROM python:3.12-slim
WORKDIR /app
COPY bot.py personalidad.txt ./
ENV DATA_DIR=/data PORT=8080
EXPOSE 8080
CMD ["python","-u","bot.py"]
