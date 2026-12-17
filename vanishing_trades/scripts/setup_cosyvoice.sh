#!/usr/bin/env bash
# CosyVoice 2 本机环境安装（~/CosyVoice，Python 3.10 venv）
set -euo pipefail

COSY_ROOT="${COSYVOICE_ROOT:-$HOME/CosyVoice}"
PY="${PYTHON310:-python3.10}"

if [[ ! -d "$COSY_ROOT" ]]; then
  echo "克隆 CosyVoice ..."
  git clone --recursive https://github.com/FunAudioLLM/CosyVoice.git "$COSY_ROOT"
fi

cd "$COSY_ROOT"
if [[ ! -d third_party/Matcha-TTS/.git ]]; then
  git submodule update --init --recursive
fi

if [[ ! -x "$COSY_ROOT/.venv/bin/python" ]]; then
  echo "创建 venv ($PY) ..."
  "$PY" -m venv .venv
fi

# shellcheck disable=SC1091
source "$COSY_ROOT/.venv/bin/activate"
pip install -U pip 'setuptools==69.5.1' wheel

echo "安装 PyTorch 2.3.1 (CosyVoice 兼容) ..."
pip install torch==2.3.1 torchaudio==2.3.1

echo "安装 CosyVoice 推理依赖 ..."
pip install \
  'numpy==1.26.4' \
  conformer==0.3.2 \
  HyperPyYAML==1.2.3 \
  inflect==7.3.1 \
  librosa==0.10.2 \
  modelscope==1.20.0 \
  omegaconf==2.3.0 \
  onnx==1.16.0 \
  onnxruntime==1.18.0 \
  protobuf==4.25 \
  pydantic==2.7.0 \
  rich==13.7.1 \
  soundfile==0.12.1 \
  transformers==4.51.3 \
  wetext==0.0.4 \
  tqdm \
  diffusers==0.29.0 \
  hydra-core==1.3.2 \
  lightning==2.2.4 \
  x-transformers==2.11.24 \
  gdown==5.1.0 \
  matplotlib==3.7.5 \
  pyworld==0.3.4 \
  wget==3.2 \
  pyarrow==18.1.0 \
  tiktoken \
  grpcio==1.57.0 \
  torchcodec

pip install --no-build-isolation openai-whisper==20231117

if [[ ! -f "$COSY_ROOT/pretrained_models/CosyVoice2-0.5B/cosyvoice2.yaml" ]]; then
  echo "下载 CosyVoice2-0.5B (~2.5GB，HuggingFace) ..."
  pip install -q huggingface_hub
  python -c "
from huggingface_hub import snapshot_download
snapshot_download('FunAudioLLM/CosyVoice2-0.5B', local_dir='pretrained_models/CosyVoice2-0.5B')
"
fi

python cosyvoice_tts.py check
echo ""
echo "测试: python cosyvoice_tts.py single \"1883年，布鲁克林大桥历经14年建成\""
echo "vanishing_trades: ./scripts/run_episode_local.sh <trade> zh --tts-engine cosyvoice"
