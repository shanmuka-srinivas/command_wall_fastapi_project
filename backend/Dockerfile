FROM python:3.12-slim
WORKDIR /app 
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade -r requirements.txt 
COPY src ./src
COPY authentication ./authentication
COPY connectors ./connectors
COPY .env ./.env
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]





