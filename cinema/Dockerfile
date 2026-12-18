FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04
RUN apt-get update && apt-get install -y python3 python3-pip python3-dev build-essential cmake ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /studio
COPY requirements.txt requirements-cpu.txt ./
RUN python3 -m pip install --no-cache-dir -r requirements.txt -r requirements-cpu.txt
COPY . .
ENV NEXARYS_HOST=0.0.0.0 PORT=7860
EXPOSE 7860
CMD ["python3","app.py"]
