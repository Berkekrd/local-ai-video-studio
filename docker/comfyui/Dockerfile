FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime
RUN apt-get update && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
ARG COMFY_REF=v0.3.76
RUN git clone --branch ${COMFY_REF} --depth 1 https://github.com/comfyanonymous/ComfyUI.git /opt/ComfyUI
WORKDIR /opt/ComfyUI
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd -u 1000 -m comfy && chown -R comfy:comfy /opt/ComfyUI
USER comfy
