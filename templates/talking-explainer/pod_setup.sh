#!/bin/sh
# Runs INSIDE the GPU pod (the agent starts it with exec-pod: `nohup sh /workspace/pod_setup.sh > /workspace/setup.log 2>&1 &`).
# Downloads the models the explainer needs into ComfyUI/models, skipping files already there, in parallel.
# Default: the Wan clip models only (~38 GB). `sh pod_setup.sh qwen` adds Qwen-Image and Qwen-Image-Edit (~53 GB)
# for projects with "startModel"/"endModel": "pod".
# `sh pod_setup.sh avatar` is the avatar pod (studio step ⓵½, audio-only takes): Wan 2.2-S2V + its audio encoder
# (~17 GB, no Wan first-last-frame models), the RIFE and SeedVR2 ComfyUI nodes, LatentSync 1.6 in its own venv
# (Python kept on /workspace so a pod restart does not break it), and the LatentSync worker; it then restarts
# ComfyUI so the new nodes load. SeedVR2 downloads its own 3B model (~7 GB) on first use.
# Progress: /workspace/setup.log ; finished when it prints "SETUP DONE" (or "SETUP FAILED <file>").
# File names must match comfy.py (WAN, QWEN). Sizes: Wan set ~38 GB, Qwen set ~53 GB.
set -u
M=$(ls -d /workspace/runpod-slim/ComfyUI/models /workspace/ComfyUI/models /ComfyUI/models 2>/dev/null | head -1)
[ -z "$M" ] && { echo "SETUP FAILED no ComfyUI/models"; exit 1; }
HF=https://huggingface.co
C=$(dirname "$M")

avatar_tools() {  # RIFE + SeedVR2 nodes, LatentSync and its worker, then a ComfyUI restart
  PY=$(ls -d "$C"/.venv*/bin/python 2>/dev/null | head -1)
  cd "$C/custom_nodes" || return 1
  [ -d ComfyUI-Frame-Interpolation ] || git clone -q https://github.com/Fannovel16/ComfyUI-Frame-Interpolation
  "$PY" -m pip install -q -r ComfyUI-Frame-Interpolation/requirements-no-cupy.txt && echo "node RIFE ok" || return 1
  [ -d ComfyUI-SeedVR2_VideoUpscaler ] || git clone -q https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler
  "$PY" -m pip install -q -r ComfyUI-SeedVR2_VideoUpscaler/requirements.txt && echo "node SeedVR2 ok" || return 1
  cd /workspace
  [ -d LatentSync ] || git clone -q https://github.com/bytedance/LatentSync.git
  cd LatentSync || return 1
  export UV_PYTHON_INSTALL_DIR=/workspace/.uv-python  # on the volume, so the venv survives a pod restart
  pip install -q uv
  [ -x .venv/bin/python ] || uv venv -q -p 3.10 .venv || return 1
  # no `activate`: it reads unset variables, which `set -u` refuses
  uv pip install -q --python .venv/bin/python -r requirements.txt huggingface_hub || return 1
  HFC=$(ls .venv/bin/hf 2>/dev/null || command -v hf || echo .venv/bin/huggingface-cli)
  [ -s checkpoints/latentsync_unet.pt ] || "$HFC" download ByteDance/LatentSync-1.6 whisper/tiny.pt latentsync_unet.pt --local-dir checkpoints
  [ -s checkpoints/latentsync_unet.pt ] && echo "LatentSync ok" || return 1
  # the worker: runs each job file the agent's avatar.py drops into ComfyUI/input (lsjob_<name>.json)
  cat > /workspace/ls_worker.sh <<EOF2
#!/bin/sh
IN=$C/input
cd /workspace/LatentSync && . .venv/bin/activate
while true; do
  date +%s > \$IN/ls_heartbeat.txt
  for j in \$IN/lsjob_*.json; do
    [ -e "\$j" ] || continue
    mv "\$j" "\$j.run"
    V=\$(python -c "import json,sys;print(json.load(open(sys.argv[1]))['video'])" "\$j.run")
    A=\$IN/\$(python -c "import json,sys;print(json.load(open(sys.argv[1]))['audio'])" "\$j.run")
    O=\$IN/\$(python -c "import json,sys;print(json.load(open(sys.argv[1]))['out'])" "\$j.run")
    rm -f "\$O" "\$O.err"
    PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python -m scripts.inference --unet_config_path configs/unet/stage2_512.yaml \\
      --inference_ckpt_path checkpoints/latentsync_unet.pt --video_path "\$V" --audio_path "\$A" --video_out_path "\$O.tmp.mp4" \\
      --inference_steps 20 --guidance_scale 1.5 --enable_deepcache > /workspace/ls_last.log 2>&1 \\
      && mv "\$O.tmp.mp4" "\$O" || tail -c 1500 /workspace/ls_last.log > "\$O.err"
    rm -f "\$j.run"
  done
  sleep 5
done
EOF2
  printf '#!/bin/sh\npkill -f ls_worker.sh; nohup sh /workspace/ls_worker.sh > /workspace/ls_worker.log 2>&1 &\n' > /workspace/ls_worker_start.sh
  sh /workspace/ls_worker_start.sh && echo "LatentSync worker started"
  # load the new nodes: ComfyUI-Manager's reboot restarts ComfyUI only (a pod restart would stop the worker)
  curl -s -o /dev/null -w "comfyui restart %{http_code}\n" -u "admin:${COMFYUI_PASSWORD:-}" http://127.0.0.1:8188/api/manager/reboot
  return 0
}
W22=$HF/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files
W21=$HF/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files
QI=$HF/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files
QE=$HF/Comfy-Org/Qwen-Image-Edit_ComfyUI/resolve/main/split_files
QL=$HF/lightx2v/Qwen-Image-Lightning/resolve/main

BASE="
text_encoders $W21/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors
vae $W21/vae/wan_2.1_vae.safetensors
"
FILES="
diffusion_models $W22/diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors
diffusion_models $W22/diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors
loras $W22/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors
loras $W22/loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors
"
AVATAR_FILES="
diffusion_models $W22/diffusion_models/wan2.2_s2v_14B_fp8_scaled.safetensors
audio_encoders $W22/audio_encoders/wav2vec2_large_english_fp16.safetensors
loras $W22/loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors
"
QWEN_FILES="
diffusion_models $QI/diffusion_models/qwen_image_fp8_e4m3fn.safetensors
diffusion_models $QE/diffusion_models/qwen_image_edit_2509_fp8_e4m3fn.safetensors
text_encoders $QI/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors
vae $QI/vae/qwen_image_vae.safetensors
loras $QL/Qwen-Image-Lightning-8steps-V1.1.safetensors
loras $QL/Qwen-Image-Edit-2509/Qwen-Image-Edit-2509-Lightning-8steps-V1.0-bf16.safetensors
"
MODE=${1:-}
FILES="$BASE$FILES"
[ "$MODE" = "qwen" ] && FILES="$FILES$QWEN_FILES"
[ "$MODE" = "avatar" ] && FILES="$BASE$AVATAR_FILES"
# check every link first, so a renamed file is reported in seconds rather than after 80 GB
echo "$FILES" | while read -r dir url; do
  [ -z "$dir" ] && continue
  code=$(curl -sIL -o /dev/null -w '%{http_code}' "$url")
  [ "$code" = "200" ] || { echo "SETUP FAILED $code $url"; exit 1; }
done || exit 1
echo "links ok"
# One connection is capped at a few MB/s on some hosts (an A40 on 2026-12-04: 7 MB/s, 40 min for the models),
# while 8 ranges at once pulled 73 MB/s there. So a file over 200 MB comes down in 16 ranges, joined in order.
fetch() {  # url file
  url=$1; f=$2
  total=$(curl -sIL "$url" | grep -i '^content-length' | tail -1 | tr -dc 0-9)
  if [ -z "$total" ] || [ "$total" -lt 200000000 ]; then
    curl -sL -C - -o "$f.part" "$url" && mv "$f.part" "$f" && echo "got $(basename "$f")"; return
  fi
  n=16; step=$(((total + n - 1) / n)); i=0
  while [ $i -lt $n ]; do
    a=$((i * step)); b=$((a + step - 1)); [ $b -ge "$total" ] && b=$((total - 1))
    c="$f.part.c$i"; want=$((b - a + 1)); have=$( [ -f "$c" ] && stat -c %s "$c" || echo 0)
    [ "$have" -lt "$want" ] && curl -sL --retry 5 -r $((a + have))-$b "$url" >> "$c" &
    i=$((i + 1))
  done
  wait
  # join in order, deleting each range once it is in: pieces and file side by side overflow a 60 GB volume
  : > "$f.part"; i=0
  while [ $i -lt $n ]; do cat "$f.part.c$i" >> "$f.part" && rm "$f.part.c$i"; i=$((i + 1)); done
  if [ "$(stat -c %s "$f.part")" = "$total" ]; then mv "$f.part" "$f"; echo "got $(basename "$f")"
  else echo "size mismatch $(basename "$f")"; fi
}
# the downloads run in the same subshell as their `wait`, so the script only goes on once all have finished
echo "$FILES" | {
  while read -r dir url; do
    [ -z "$dir" ] && continue
    f=$M/$dir/$(basename "$url"); mkdir -p "$M/$dir"
    if [ -s "$f" ]; then echo "have $(basename "$f")"; continue; fi
    fetch "$url" "$f" &
  done
  wait
}
for d in diffusion_models loras text_encoders vae audio_encoders; do ls "$M/$d"/*.part 2>/dev/null && { echo "SETUP FAILED partial download in $d"; exit 1; }; done
du -sh "$M"
[ "$MODE" = "avatar" ] && { avatar_tools || { echo "SETUP FAILED avatar tools"; exit 1; }; }
echo "SETUP DONE"
