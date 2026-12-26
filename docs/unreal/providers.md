# Choosing a remote editor

## Where this stands

23 December 2026. **Use a RunPod Secure RTX 4090.** It is the only host that has rendered Unreal here.

| Provider | Position for Unreal | What would change it |
|---|---|---|
| RunPod Secure | Works. Stills, HD, 4K, restores and two sites at once. USD 0.89 per GPU hour in the quotes recorded from 15 to 19 December 2026, plus about USD 0.024 an hour for 160 GB of temporary disk | |
| RunPod Community | Not tried. The catalogue returned [no site to pin](discoveries/rain-providers.md#runpod-community) | An eligible account and a confirmed site before the private volume is mounted |
| Vast | Untested. [Blocked before rental](discoveries/vast-cache.md) because no stop time enforced by the provider was found. Filling an engine cache there would also cost about USD 0.8 to 1.0 in traffic at the 18 and 19 December rates | A stop time that holds if the laptop is lost, bounded storage and a passing Vulkan draw |
| SaladCloud | Failed. [Two images on three machines](discoveries/salad-vulkan.md) saw the 4090 and could not draw on it | An image with a real Vulkan device, then a repeat on a replacement machine |
| Modal | Documentation read, nothing run | A graphics test and a cheaper case |
| AWS, Google, Azure, AirGPU | Documentation read, nothing run. The Windows fallback | A plugin that needs Windows or DX12 |

The [19 December review](discoveries/rain-providers.md) is the latest price check. Blender results on these providers say
nothing about Unreal, because Cycles needs only GPU compute and Unreal needs graphics.

The rest of this page is the first research, kept for its links and its runbook.

## First research, 15 December 2026

Prices are indicative USD before taxes, storage and transfer unless specified. A UK postcode, advertised region or API quote cannot establish stock, latency, driver support or an invoice. Compare total cost from request to verified deletion, including idle time.

### Decision 2. Qualify Linux, keep a Windows fallback

Use a local editor for the product stage if you have one. The [measured local loop](discoveries/metal-stage.md) already meets the warm still goal. The first reason to rent is to evaluate larger environments, graphics features or sustained throughput. The first Secure Pod passed a synthetic draw after installing libegl1. The editor trial took over nine minutes to extract verified layers. Prefer a bounded warm session for groups of shots. If graphics libraries or persistence fail, prefer a London EC2 G6 workstation with a graphics driver. Use a Windows user desktop if a required plugin or DX12 feature mandates it. A second machine has since [reproduced the edit](discoveries/second-host.md), and [two at once](discoveries/concurrent-delivery.md) were faster and dearer than one warm worker.

| Candidate and primary evidence | Host and graphics path to test | Operations and cost considerations |
|---|---|---|
| [Runpod Secure](https://www.runpod.io/gpu-models/rtx-5090), [Pod billing](https://docs.runpod.io/pods/pricing) | RTX 5090 32 GB, advertised $1.39/h. Tested later on an RTX 4090 at $0.89/h. Linux container, CPU and RAM depend on host. No Windows or DX12 assumption. Verify EU stock, Vulkan, render device and encoder separately. | v2 REST, SSH, scheduled stop then delete. Container disk $0.10/GB/month while running and lost on stop. Volume disk $0.10 running, $0.20 stopped. Network volume below 1 TB $0.07/GB/month even without a Pod. Confirm region, transfer policy and retention. |
| [Modal](https://modal.com/pricing), [GPU guide](https://modal.com/docs/guide/gpu) | Linux function with L4 24 GB or L40S 48 GB. No evidence of editor viewport, graphics ICD, session affinity or Windows. Select CPU and memory separately. | GPU task list rates $0.000206/s L4 or $0.000542/s L40S, about $0.74 or $1.95/h before CPU and RAM. Egress $0.04/GiB before allowances. Sandbox pricing differs. Probe a sticky batch with Volume cache and timeouts before considering interactive use. |
| [AWS EC2 G6](https://aws.amazon.com/ec2/instance-types/g6/), [London and Frankfurt](https://aws.amazon.com/about-aws/whats-new/2024/09/amazon-ec2-g6-instances-additional-regions/) | g6.4xlarge, 16 vCPU, 64 GiB, L4 24 GB. Windows graphics driver with DX12 or Linux Vulkan. Amazon DCV for human review. | EC2 API, EventBridge schedule, EBS persistence. Quote [Windows or Linux compute and egress](https://aws.amazon.com/ec2/pricing/on-demand/) plus [EBS](https://aws.amazon.com/ebs/pricing/) in eu-west-2. Account quota and actual capacity unknown. |
| [Google G2](https://docs.cloud.google.com/compute/docs/accelerator-optimized-machines), [vWS](https://docs.cloud.google.com/compute/docs/gpus/install-grid-drivers), [zones](https://docs.cloud.google.com/compute/docs/regions-zones/gpu-regions-zones) | g2-standard-16, 16 vCPU, 64 GB, L4 24 GB. Verify eligible EU zone, NVIDIA RTX Virtual Workstation driver, Windows desktop or Linux. | Compute API, instance schedule, persistent disk, [VM rates](https://cloud.google.com/compute/vm-instance-pricing). Add OS, vWS licence, disk and internet egress. Check London by machine family first. |
| [Azure NVads A10 v5](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/nvadsa10v5-series) | NV36ads_A10_v5 gives a full 24 GB A10, 36 vCPU and 440 GiB. Smaller fractions have less VRAM. Check UK South or West Europe quota and GRID image. | ARM, managed disk, auto shutdown and deallocate. Use [retail rates](https://prices.azure.com/api/retail/prices) for exact region and Windows meter. Check licence, disk and outbound data separately. |
| [AirGPU](https://airgpu.com/) and [AWS WorkSpaces Graphics](https://aws.amazon.com/about-aws/whats-new/2026/02/amazon-workspaces-personal-core-graphics-g6-gr6-g6f-bundles/) | Human-operated Windows fallback. AirGPU L4 starts at $0.90/h, 8 vCPU and 32 GB RAM, SSD $3.50/50 GB/month. WorkSpaces offers Windows Server 2022 and eligible Windows 11 BYOL. | Check streaming region and disconnect policy, Windows rights, credit expiry, disk retention and unattended shutdown. No tested AirGPU lease API here. Prefer a VM with a verifiable deadline for automation. |

The VM rows require fresh regional quotes. No inferred hourly figure from a different region or Linux-only SKU. Network latency and VM editor startup times remain unknown. Measure UK to host request p50 and p95, 10 MiB down and up, decoded still latency and optional stream jitter. Use an actual 30 fps stream to qualify NVENC. An RT-capable chip alone proves neither RT availability nor encoding.

## Private deployment runbook

1. **Before authorising anything**, check credential presence locally without printing values. Use the read-only `uv run tools/unreal_cloud.py quote --max-seconds 1800` for current RTX 4090 stock and price, including the 160 GB temporary disk. The Blender quote assumes 30 GB, which is too small for the engine. Obtain an actual private storage and egress quote, ask the director for the all-in ceiling and asset upload approval. Example arithmetic only, using hypothetical storage and transfer allowances for the whole retention period:

   ```sh
   uv run tools/unreal_benchmark.py estimate --hourly 1.39 --seconds 600 --storage 0.10 --transfer 0.20 --budget 1
   ```

   The estimate rejects invalid inputs and amounts above the ceiling. It cannot reserve funds. Use [the bounded Runpod command](../../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop) only for an existing trusted take. The controller shares the Blender API client, paginated orphan check, budget calculation, termination and billing logic. Its 160 GB disk, pinned Ubuntu worker, private volume, package setup and project restore are specific to Unreal. Never route a UE launch through the Blender image. Refuse creation without independent provider shutdown. Resolve uncertain creates by name before retry.
2. **Linux research path.** Obtain the matching [Linux installed build](https://dev.epicgames.com/documentation/unreal-engine/linux-development-quickstart-for-unreal-engine) privately or use Epic's [development container](https://dev.epicgames.com/documentation/unreal-engine/quick-start-guide-for-using-container-images-in-unreal-engine) after checking [authorised image tags and transfer sizes](discoveries/epic-images.md). Epic documents an Epic account sign-in for the precompiled ZIP. GitHub source access is a separate route. Confirm the matching version is available in the account before renting a GPU. Verify exact build, image digest and plugins before transfer. Mount a writable private project and cache outside the image. Launch as a non-root user. A source build needs the matching Epic revision, dependencies, project generation and Unreal Build Tool editor target. Use Automation Tool for build, cook and packaging only when a runtime target is needed.
3. Check [Linux requirements](https://dev.epicgames.com/documentation/unreal-engine/linux-development-requirements-for-unreal-engine) including the cited NVIDIA 570+ Vulkan baseline and the card's own driver minimum. Follow [NVIDIA's capability list](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/docker-specialized.html). Mount matching driver libraries with graphics and utility, add video for encoding and display for X11 when needed. A compute-only container may lack the Vulkan ICD. Reject software adapters. Run `vulkaninfo --summary` and `uv run tools/unreal_benchmark.py probe` inside the worker. Check the actual RHI in editor.log and repeat the [live test](../../examples/unreal-studio/README.md). RenderOffscreen still needs a working graphics device and viewport. Try a private accelerated X session if necessary. A virtual display alone cannot supply GPU acceleration.
4. **Windows research path.** Use a licensed Windows image with vendor graphics driver, DX12 and SM6. Obtain the matching editor via the Launcher on the private disk. Set UNREAL_EDITOR, verify dxdiag and editor adapter logs, run the controller in an interactive user session. Test disconnect, lock and reconnection separately with stills before and after each. A service in session zero or RDP changing the display adapter can invalidate results. Use an authenticated workstation stream for manual plugin setup. No Windows unattended claim.
5. On a qualified private Linux host put the trusted checkout in ~/agent-video-toolkit, pin the same commit, run `uv sync --frozen`, set UNREAL_EDITOR and run the local supervisor with both limits. Verify the SSH host key out of band. Use an SSH config alias with a dedicated identity and no agent forwarding. From the laptop run the commands below. The relay uses a fixed SSH command and JSON on stdin. The host needs only the running default stage. No HTTP, public object bucket or Python execution verb is required. The relay has offline tests only.

   ```sh
   uv run tools/unreal_remote.py status --host studio
   uv run tools/unreal_remote.py load --host studio --file examples/unreal-studio/stage.json
   uv run tools/unreal_remote.py capture --host studio --mode draft
   uv run tools/unreal_remote.py save --host studio
   uv run tools/unreal_remote.py stop --host studio
   ```

6. Stop the editor, verify backup and transfer results, then **terminate the provider resource** and check by ID and name. Editor stop never stops billing. Preserve approved volumes only, record their next charge and reconcile posted bills. If contact fails use the independent provider deadline and check for surviving disks. Never send provider credentials into an image or expose MCP, Remote Control, the desktop or a mailbox publicly.
