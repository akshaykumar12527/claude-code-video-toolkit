# Offscreen Vulkan on a Secure Pod

> **Update.** The next step named at the end is done. A [licensed editor](linux-stage.md) ran on this route as a non-root user and returned a movie.

15 December 2026, toolkit base 97ccddb plus the probe in this change. The question was whether a Linux GPU container can return real graphics pixels before we put a licensed editor on it.

![Returned RTX 4090 readback](../../../examples/unreal-studio/vulkan-4090.png)

**Verified for one Pod.** Two draws on the same NVIDIA GeForce RTX 4090 in EUR-IS-2 produced identical PNGs. The driver reported 595.112.07, 24564 MiB, Vulkan 1.4.329 and discrete NVIDIA hardware. The placement returned 12 vCPUs and 100 GB host RAM. The shader draws an orange triangle on a navy target without a window. The laptop checked every pixel after transfer. PNG SHA-256 was `b1ba9946806ab00c0d74fc817077946f52fc0bedd5d14e2a809a6ba6b8665cab`.

**Observed failure and fix.** The official runpod-torch-v280 image was `runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404`. No official template matched Vulkan. The Pod ran without exposed ports or persistent mounts, with NVIDIA_DRIVER_CAPABILITIES set to compute,utility,graphics,video. CUDA tooling, libvulkan.so.1, the NVIDIA ICD and libGLX_nvidia.so.0 were present. wgpu found no adapter. Even after installing vulkan-tools the loader failed at vkCreateInstance with ERROR_INCOMPATIBLE_DRIVER. Loader diagnostics showed repeated searches for libEGL.so.1 and ldconfig reported no match. Installing Ubuntu libegl1 1.7.0-1build1 on the same running Pod fixed both vulkaninfo and the draw. No driver replacement or display server was needed. Loader package libvulkan1 was 1.3.275.0-1build1.

**Reproduction on an already approved disposable Ubuntu GPU host.** Use a pinned trusted image, a provider stop deadline and a terminal session that can run commands privately. This exercise used Runpod's authenticated command runner. Copy only the [standalone script](../../../examples/unreal-studio/vulkan_probe.py). Run the package steps as an administrator inside the temporary container.

```sh
apt-get update
apt-get install -y --no-install-recommends libegl1 libvulkan1 vulkan-tools
export XDG_RUNTIME_DIR="$(mktemp -d)"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
vulkaninfo --summary
python -m pip install --target /tmp/probe wgpu==0.33.0
PYTHONPATH=/tmp/probe python vulkan_probe.py > probe.json
```

Return the small JSON through the authenticated channel. On the laptop use a fresh destination and inspect the resulting image.

```sh
uv run tools/unreal_benchmark.py verify-vulkan scratch/probe.json --out scratch/probe.png
```

**Control.** Mesa llvmpipe with LLVM 20.1.2 in a local Linux container rendered successfully with `--software`. The unmodified hardware path refused it. Green differed by at most one code value between the CPU and GPU readbacks. Never identify a GPU by pixel colour or file hash alone. The verifier checks the trusted probe's reported backend, hardware flag and device along with the transferred digest and raster. This is diagnostic evidence, not remote attestation.

**Cost and cleanup.** One Secure Pod at $0.89 per GPU hour with 30 GB temporary disk. A ten-minute ceiling at [published disk rates](https://docs.runpod.io/pods/pricing) was about $0.15. Provider stopAt was read back before testing. A 525-second sleep with restart policy NEVER and terminateOnExit provided another limit. The controller explicitly terminated the Pod after the second draw, received HTTP 204 and verified an empty Pod list. The first read returned an empty bucket. A later Pod billing query for 01:00 to 02:00 UTC on 15 December 2026 showed 106.648 billed seconds and $0.026366 GPU cost rounded to six decimals. Disk and CPU charges were zero. The private ledger records the full amount. An early command returned 409 while the container was starting. Reuse the same allocation and retry readiness.

**Limits and next practice.** The first successful probe command took 1.91 s including Python and device startup. The next command included capability queries and took 2.405 s. Neither is Unreal latency. Acceleration structure, ray query and ray tracing pipeline extensions were advertised, with 64-bit shader integer and buffer atomic support. No ray tracing, NVENC, Unreal viewport, shader compilation, Lumen or Movie Render Queue was tested remotely. The Blender image already includes libegl1 but its Vulkan path remains untested. Keep the driver capabilities and EGL loader in the future private image. Run this check as the eventual editor user before staging assets. Verify [Epic Linux requirements](https://dev.epicgames.com/documentation/unreal-engine/linux-development-requirements-for-unreal-engine) and [NVIDIA graphics capabilities](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/docker-specialized.html). Next prove a licensed editor can start as a non-root user and return an actual stage frame.
