FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless tini \
    && rm -rf /var/lib/apt/lists/*
ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
ENV PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir pyspark==3.5.7 delta-spark==3.3.2 boto3==1.40.74 pytest==8.4.2
WORKDIR /workspace
ENTRYPOINT ["/usr/bin/tini", "--"]
