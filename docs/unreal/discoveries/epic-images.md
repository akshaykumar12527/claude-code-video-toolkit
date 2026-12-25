# Checking Epic images before a GPU lease

15 December 2026. **Initial metadata check.** From macOS arm64 with GitHub CLI access, identify an editor image for the 5.9.0 speaker stage without downloading the layers. [Epic's guide](https://dev.epicgames.com/documentation/unreal-engine/quick-start-guide-for-using-container-images-in-unreal-engine) illustrates 4.27. Check actual versions for the project.

| Official GHCR tag | Layers | Sum of compressed layer bytes |
|---|---:|---:|
| [dev-slim-5.9.0](https://github.com/orgs/EpicGames/packages/container/unreal-engine/1741399288) | 30 | 25,225,243,413 |
| [dev-5.9.0](https://github.com/orgs/EpicGames/packages/container/unreal-engine/1741398194) | 32 | 34,975,624,327 |

**Observed.** The source repository became readable after account linking. GitHub Packages listed both versions, while Docker still attempted anonymous access and got HTTP 401. Authenticated read-only requests to GHCR returned both Docker V2 manifests. A failed anonymous request cannot establish that a tag is absent. A successful metadata read does not configure a Pod to pull private layers.

**Reproduce.** Check repository access and package availability. With a separately authenticated Docker client following Epic's instructions, inspect the manifest without pulling. The commands require jq.

```sh
gh repo view EpicGames/UnrealEngine --json viewerPermission
gh api 'orgs/epicgames/packages/container/unreal-engine/versions?per_page=100' --jq '.[] | select(.metadata.container.tags | index("dev-slim-5.9.0")) | .name'
docker buildx imagetools inspect --raw ghcr.io/epicgames/unreal-engine:dev-slim-5.9.0 | jq -e '.layers | {count:length,bytes:map(.size)|add}'
```

**Recommendation.** First investigate ghcr.io/epicgames/unreal-engine@sha256:24aec43b98e8adce5608901e80f7ae69c1374ff897cc9be93110b8117f49211d on a private GPU host. Confirm the digest again before deployment. [Epic's overview](https://dev.epicgames.com/documentation/unreal-engine/overview-of-containers-in-unreal-engine) describes the slim development image. Compressed sizes do not establish expanded disk requirements, cache hits or startup time. Keep the local editor until a remote restore, edit, capture, queue render and second restore work and the source assets have a separate backup. No engine layer download, cloud startup or plugin validation was part of this check.

## What the pinned slim image requests

**Verified configuration, 15 December 2026.** The SHA256 of the manifest and its small config blob matched their supplied digests. The config declares linux/amd64, user ue4, working directory /home/ue4/UnrealEngine, no entrypoint and command /bin/bash. NVIDIA_DRIVER_CAPABILITIES includes graphics, compat32, utility, compute, display and video. Inspect these fields with an authenticated client without pulling filesystem layers.

```sh
docker buildx imagetools inspect --format '{{json .Image}}' ghcr.io/epicgames/unreal-engine@sha256:24aec43b98e8adce5608901e80f7ae69c1374ff897cc9be93110b8117f49211d | jq '{os, architecture, user:.config.User, cwd:.config.WorkingDir, cmd:.config.Cmd, entrypoint:.config.Entrypoint}'
```

**Deployment plan.** Use a bounded foreground command because an unattached shell can exit. Confirm the effective UID, available disk, actual editor executable, Python and Pillow before testing. The controller now checks the candidate path /home/ue4/UnrealEngine/Engine/Binaries/Linux/UnrealEditor. The config alone cannot verify its presence. Check mounted driver libraries and the selected Vulkan device in the private logs. Run the [two-frame check](../../../examples/unreal-studio/README.md#one-command-editor-check). Leave all ports closed for a provider command session.

Use a separate short-lived [read:packages credential](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) in [Runpod Container Registry Auth](https://docs.runpod.io/get-started/credentials). Scope applies across readable packages. Keep it out of the Pod environment, build arguments and toolkit. Remove the credential and revoke the token after the trial. A local GitHub CLI login does not authenticate the provider.

## Two Runpod pulls stopped at the registry

**Observed 15 December 2026, 10:11 to 10:17 UTC, toolkit 3af00bc.** Runpod v2 registry creation accepts a name, username and password. The Pod takes the credential ID and a fully qualified image separately. The [console guide](https://docs.runpod.io/get-started/credentials) also mentioned a URL field, absent in the operator's form. Use the ghcr.io prefix on the image. No default registry assumption is needed.

Both attempts used one Secure RTX 4090 at $0.89 per GPU hour, 120 GB ephemeral container disk, no mounts or ports, a 25 minute provider deadline and a sleep command limited to 1390 seconds with restart policy NEVER and termination on exit. Verified the provider settings after creation. Two earlier capacity rejections produced no Pod. A RUNNING allocation can still return HTTP 409 for a command while its image downloads.

| Placement | Private pull result | Creation request through confirmed cleanup |
|---|---|---|
| US-IL-1 | Digest pull downloaded and extracted layers, then repeated TOOMANYREQUESTS | 123 seconds |
| EU-RO-1 | Same error. Checked that dev-slim-5.9.0 matched the digest, then changed to that tag on the same Pod. More layers verified before the rate limit recurred. | 221 seconds |

Both deletes returned 204 and each subsequent list was empty. These intervals include API time. At the quoted rate plus [temporary disk](https://docs.runpod.io/pods/pricing), charging every second would cost about $0.087 combined. Initial billing checks returned no rows. Later reads by Pod ID showed $0.029426 for US-IL-1 and $0.054689 including disk for EU-RO-1, rounded to six decimals. The combined bill was $0.084115. No editor process, toolkit payload, GPU rendering or full image pull was verified. The logs do not establish which quota fired.

**Earlier plan, superseded by serial staging below.** Avoid more direct GPU pulls until the staging path changes. On a private authorised Linux host, test a single concurrent layer transfer with bounded backoff and digest verification. [Skopeo copy](https://github.com/podman-container-tools/skopeo/blob/main/docs/skopeo-copy.1.md) supports --image-parallel-copies and --retry-times. [Docker](https://docs.docker.com/reference/cli/docker/image/pull/) exposes download concurrency on the daemon. The Runpod Pod request did not expose a daemon setting. A private staging destination needs separate approval, a storage and transfer quote, a retention limit and a plan for getting the image onto the final worker. Never publish the engine to a public registry. This recovery path is untested.

## Checking a private cache

**Verified locally with metadata and test blobs.** The pinned slim manifest contains 30 layers and one config, 25,225,261,528 bytes combined. The largest single blob is 13,397,860,863 bytes. With just the original manifest present, the following check returned zero verified objects and exit status 1. Offline tests cover a complete synthetic directory and a modified layer of unchanged length. The later staging run checked the complete image during transfer.

```sh
uv run tools/unreal_benchmark.py image-cache /private/staging/slim-5.9.0
```

The verifier expects Skopeo's [directory layout](https://github.com/containers/image/blob/main/directory/directory_transport.go) with the original manifest.json and unprefixed SHA256 filenames. Pin the source by digest and preserve digests during copy. Only a successful exit verifies all payloads. A matching image says nothing about runtime graphics. The [global volume test](stage-restore.md#replicating-across-data-centres) proved small file retention. A Pod must boot a separate lightweight image before it can read that volume. An archive there cannot replace the provider's initial container pull. Stage into private storage and materialise the editor on a local filesystem with executable permissions before launch. The provider registry credential is for pulls and is unavailable to a staging tool inside a running Pod.

## Serial staging on a private volume

**Observed 15 December 2026.** See the [operator instructions](../../../examples/unreal-studio/README.md#stage-the-pinned-private-editor). Objective was to retain completed layers between leases while keeping engine data off the laptop. We used a public Python worker image with a private global mount in EUR-IS-1. The Linux amd64 Python 3.12.16 image was docker.io/library/python@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d. Each Secure RTX A4000 lease cost $0.25 per GPU hour with 32 GB temporary disk. The worker did no GPU rendering. The global volume requires a compatible Pod. No ports, no restart, termination on exit, a 42.5 minute command timeout and an independent 45 minute provider stop time. Check both the volume ID and the actual mount. An exclusive writer is essential.

**Credential setup.** The console rejected a secret name beginning with RUNPOD. Use UNREAL_GHCR for the stored name. The provider expands the prefixed reference in the [template](https://docs.runpod.io/pods/templates/secrets). The staging process reads EPIC_PULL_TOKEN, authenticates to GHCR for pull access and never forwards the registry header to a redirected download host. No private image, private log, token or signed download URL belongs in Git. Give the editor a separate worker without that secret.

**Results and failure modes.** Blob numbers here include the config as number one. The first worker verified 21 files totalling 8,574,394,771 bytes in 502.98 seconds after authentication. This included reading back the 5,052,371,984 byte editor binaries layer. Blob 22, the plugins layer, returned HTTP 429 on four attempts with waits of 10, 20 and 40 seconds. No completion manifest was published. The partial cache survived termination.

The dev-5.9.0 image contains the same 13,397,860,863 byte plugins layer with exactly the same digest. Switching from slim to full adds bytes without changing this dependency. [GitHub lists a 10 GB layer limit](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry). The manifest still references this larger layer. A successful HEAD and a 307 download redirect did not establish that the entire layer could be read. We have no evidence identifying the quota that caused the 429.

After a cooldown a second worker requested the largest layer first. A 429 from the registry was followed by an actual download after ten seconds. At least 7,902,068,736 bytes arrived before validation failed. The original implementation reported only ValueError. It could not distinguish a short read from a bad digest. The revised helper reports both separately, continues interrupted transfers only from a matching HTTP 206 response and verifies the entire SHA256 before publishing. Previously verified volume objects are checked again. An incomplete local file does not survive worker termination.

**Layout decision.** The pinned image configuration history shows eight COPY layers at positions 17 through 24 for the installed editor, binaries, content, extras, intermediate files, plugins, source and derived data. Only those layers are selected by restore_engine.py. The remaining system and user setup is the responsibility of the graphics host. This is specific to the pinned digest. Do not infer the same layout for later tags. Offline tests include a miniature tar archive, rejection of corrupted input before extraction and a check that unrelated files are excluded.

**Verified recovery.** The third worker requested the largest layer first. A short read ended at 11,953,766,400 bytes. A retry returned HTTP 429 at the registry, so the helper waited 20 seconds. The subsequent response matched the requested range starting at 11,953,766,400. The full 13,397,860,863 byte digest passed on local disk and on the volume. Including the interruption, that file took 697.69 seconds. Treat the observed 429 as transient in this case. The published layer limit alone did not predict the outcome.

The helper rechecked earlier blobs, wrote another 16,650,866,757 bytes, verified all 31 files and published the 6,638 byte manifest. Total object payload including the manifest was 25,225,268,166 bytes. The last blob completed 932.85 seconds after starting the transfer loop on the third worker. Three Pod creation requests through verified deletion lasted 643, 396 and 976 seconds respectively, about $0.14 at the quoted GPU rate before disk and operation charges. Initial billing was pending. No part of this test required a local Docker pull or a Mac installation. Keep only the private volume, never distribute the cache. Use an independently verified backup for creative assets.

**What to retry.** Use the same volume and digest after cooldown. The command can reuse every complete object and needs local space for only one compressed layer at a time. A download interrupted by the end of the worker lease starts that layer over. A partial write at the destination is a separate failure. The helper deliberately leaves damaged objects untouched. Diagnose privately, then use a clean destination for recovery if needed. No second writer should share the destination.

**Follow-up.** A separate [Linux graphics worker](linux-stage.md) restored these layers and rendered the test movie twice without a registry credential.
