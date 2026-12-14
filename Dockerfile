FROM python:3.14-alpine
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY app.py transport.py ./
COPY keys/ keys/
COPY network/ network/
COPY router/ router/
COPY server/ server/
ENV HOST=0.0.0.0
EXPOSE 8010 8011
CMD ["python", "-u", "app.py"]
