FROM python:3.11-slim

RUN pip install --no-cache-dir pymodbus[simulator] flask requests

WORKDIR /app
COPY convert_template.py api.py entrypoint.sh ./
RUN chmod +x entrypoint.sh

# Default template/defaults dirs (mount your own)
RUN mkdir -p /app/templates /app/defaults

EXPOSE 502 8080 8081

ENTRYPOINT ["/app/entrypoint.sh"]
