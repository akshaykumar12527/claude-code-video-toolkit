# Render a resumable Cycles film locally

Run from the repository root with uv, Blender 5.3.0, FFmpeg and ffprobe. Use a clean Blender configuration. This example creates six frames with a score, checks the result and leaves a one second MP4. It needs no cloud credentials or vendor extras. The initial sync may download packages. To compare this with other ways to render, see [which path for a slow render](../../blender-cloud-studio.md#which-path-for-a-slow-render).

## Start with a fresh checkout

```sh
uv sync --frozen
mkdir -p scratch
run=$(mktemp -d "$PWD/scratch/batch.XXXXXX")
export BLENDER_USER_CONFIG="$run/blender"
mkdir -p "$BLENDER_USER_CONFIG"
cat > "$run/spec.json" <<'SCENE'
{
  "fps": 6, "resolution": "96x64", "engine": "cycles", "samples": 80,
  "cast": [{"id": "dev"}],
  "shots": [
    {"id": "wide", "dur": 0.5, "type": "wide"},
    {"id": "face", "dur": 0.5, "type": "closeup"}
  ],
  "score": [{"from": 0, "to": 1, "mood": "calm"}]
}
SCENE
cat > "$run/config.json" <<'CONFIG'
{
  "project": "demo", "toolkit_revision": "example", "independence": "independent",
  "image_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "execution": {
    "providers": [], "regions": [], "sensitivity": "private",
    "destination": "frames", "strategy": "balanced", "backends": ["CUDA"],
    "vram_gib": 16, "ram_gib": 16, "cpu_cores": 2, "batch_size": 1,
    "max_workers": 1, "max_seconds": 600, "provision_seconds": 180,
    "idle_seconds": 60, "lease_seconds": 120, "max_retries": 1,
    "max_hourly_usd": 0, "budget_usd": 0, "project_budget_usd": 0
  }
}
CONFIG
batch_demo() { uv run --offline --no-sync tools/blender_render.py batch "$@"; }
batch_demo prepare "$run/spec.json" --config "$run/config.json" --out "$run/job"
job="$run/job/job.json"
batch_demo plan "$job"
batch_demo reference "$job"
batch_demo status "$job" --text
batch_demo report "$job"
batch_demo assemble "$job"
ffprobe -v error -show_entries stream=codec_type,nb_frames -of json "$run/job/film.mp4"
```

The empty allowlists and zero spending limits disable cloud placement. The local reference renders on CPU. The GPU backend field describes potential placements only. Expect no eligible offer, six valid frames, zero committed USD, zero active workers and both video and audio streams. Keep the printed job path. Scratch is disposable. Use durable private storage for a real project.

## Resume or diagnose

In a new shell, set job to the absolute job.json path. Keep the whole job directory together. Run these commands from the toolkit root.

```sh
export BLENDER_USER_CONFIG="$(dirname "$(dirname "$job")")/blender"
uv run tools/blender_render.py batch status "$job"
uv run tools/blender_render.py batch logs "$job"
uv run tools/blender_render.py batch resume "$job"
uv run tools/blender_render.py batch assemble "$job"
```

| Observation | Action |
|---|---|
| A local run stopped | Stop the old process and wait for its leases to expire. Resume with the original job. The original duration limit still applies. |
| A blob is missing | Assembly checks the sequence. Resume to repair missing or damaged frames within the job limits, then assemble again. Preserve the journal and good blobs. |
| Execution exits 2 | Read the JSON state or error. A FAILED or CANCELLED job is terminal. Prepare a new job in a new directory. A successful status query can describe a failed job. |
| You want to stop permanently | Run `uv run tools/blender_render.py batch cancel "$job"` for this CPU reference only. For a supervised marketplace job use [journal cancellation](OPERATIONS.md#cancel-a-supervised-marketplace-job). For marketplace incidents follow [host loss recovery](OPERATIONS.md#if-the-controller-host-is-lost). |
| Job or asset mismatch | Restore the exact prepared files or prepare a new job. Changing a provider, scene, settings or frame list requires fresh preparation. |
| Preparation says a picture is "not in the subpath" | A screen, phone or card shows a file above the job folder. [Pack the scene](../../blender-cloud-studio.md#which-path-for-a-slow-render) and use `batch package`. |
| Assembly rejects the timeline | Use all frames of an opaque film. For whole selected shots use assemble with --clips. For animation on twos or threes use the exact pose list described below. |

## Moving an existing workflow

Keep existing Blender check and render commands, [RunPod studio](../../blender-cloud-studio.md) sessions and [Modal setup](../../modal-setup.md) for existing projects. Batch preparation uses a separate directory and journal. Never import an active rental or copy credentials into it. Use [package](OPERATIONS.md#authored-cycles-scenes) for trusted authored Cycles files. Bake simulation state first. Record the actual toolkit revision for production work.

[Optional providers](research/setup.md) can be configured individually. Use [offline plans](OPERATIONS.md) for offers and [operator rehearsals](OPERATIONS.md#rehearse-marketplace-controls) for simulated approvals. Only `batch submit --approve-start` rents a worker, and only for [one approved public job](OPERATIONS.md#submit-one-supervised-public-worker). For audit and billing use [private controller records](OPERATIONS.md#audit-marketplace-resources). Read the [release limits](RELEASE.md) before considering supervised trials.

On the [matched public fixture](benchmarks/FINALISTS.md), SaladCloud had the lower modeled compute cost per valid delivery at USD 0.000749 versus Vast.ai at USD 0.001377. Vast had the shorter median complete run at 299 seconds versus 385 seconds. These trials used RTX 4090 workers. Final bills and matched RunPod and Modal comparisons are outstanding. Choose only among configured, permitted providers and verify current prices before estimating a new project.


## Animate on twos or threes

Keep the original scene frame rate and unit frame step. Declare every camera cut in the job's shots. Choose the pose numbers in the top-level `frames` array of the preparation or packaging config. Start at the first frame of each shot and advance by the hold length within that shot. A final short hold stops at the cut.

For the six-frame example above, the two shots cover 1–3 and 4–6. Prepare a new job with `"frames": [1, 3, 4, 6]` added to the config. Run the reference as before and use `batch_demo assemble "$job" --hold 2` with that new job path. The local output is `film-hold-2.mp4`. Its six frames show poses 1, 1, 3, 4, 4, 6. The score and frame rate stay on the original timeline. For threes, request 1 and 4 and use `--hold 3`.

This option holds the entire picture, including camera motion. Use it only when the motion is designed for that cadence. Missing, extra or off-beat poses fail validation. Default assembly still requires all frames. Clip export requires whole shots without holds.

### Vary the length of a hold

To choose poses by how far the action moves, see [motion holds](../../blender/discoveries/motion-holds.md).

For a six-frame film with a cut between frames 3 and 4, request `"frames": [1, 2, 4]` in a fresh job. Render those three poses. Save `[1, 2, 3]` in a local file called `lengths.json`. Run `batch_demo assemble "$job" --hold-lengths lengths.json`. The output `film-variable.mp4` shows poses 1, 2, 2, 4, 4, 4. With a controller journal the filename also includes a unique suffix.

Each positive integer counts the number of frames to show its pose, including the first frame. The counts must land exactly on each requested pose, include the first frame of every shot and cover the full film. The command rejects a hold across a cut. A long pause freezes the whole image while the score continues. Keep the timing file with the shot list. Use this option alone or with `--journal`. It cannot be combined with `--hold` or `--clips`.
