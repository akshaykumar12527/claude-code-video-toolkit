# Starting a saved take from the laptop

> **Update.** Idle expiry after a client disconnects has since [been tested live](managed-authoring.md#recovery-in-romania). Later starts ranged from about 5 to 19 minutes, so treat 389 seconds as one good run.

15 December 2026. **Verified once end to end** on Runpod Secure EUR-IS-1. The goal was to replay the [two-worker speaker](speaker-leases.md) from a Mac without launching Unreal locally. Follow the [operator instructions](../../../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop). The cache, credentials and trusted snapshot must already exist.

## What changed

The earlier restore fetched, verified and extracted each of eight pinned layers in sequence. The optional --prefetch mode uses three readers and keeps GNU tar extraction ordered. Each layer still passes byte count and SHA256 checks before extraction. A failed layer discards the temporary engine tree. Budget space for all compressed inputs at once plus the expanded editor, caches and outputs. The worker uses 160 GB of temporary storage. Keep serial mode on smaller hosts.

The worker now installs Python first, then overlaps engine restoration with graphics and FFmpeg packages. Only the editor user runs the restore and editor scripts. The dedicated controller shares the toolkit Runpod API, catalog, budget, orphan, cleanup and billing functions. It sends a verified allowlisted ZIP through provider exec. Pod lifetime is bounded independently of the laptop. The private snapshot remains the source of truth. This controller has no edit or arbitrary shell operation.

## Trial 1. Cancellation in Illinois

An initial implementation allowed the scheduler to choose any location. US-IL-1 took 316 seconds just to fetch 148 MB of Ubuntu packages. The first version waited for the entire install before extracting Unreal. The speaker snapshot restored in 8.217 s. The first small engine layer took 45.43 s. The second layer was still extracting after the combined startup exceeded 14 minutes. The controller cancelled the named lease before editor readiness. It confirmed deletion and recorded 883.43 s through cleanup. A separate account list was empty. This was an incomplete startup. A single slow run cannot isolate storage locality from network, CPU and filesystem differences.

This motivated the package overlap and repeated --data-center option. A location filter with zero eligible stock refuses to rent. The operator can quote again before committing. Never silently widen a region constraint.

## Trial 2. Ready in 389.43 seconds in Iceland

Runpod Secure RTX 4090, EUR-IS-1, Ubuntu 24.04 amd64, pinned Epic dev-slim 5.9.0 build 61469031, Vulkan, controller Pillow 10.2.0. Same saved speaker and preset sequence as the earlier recovery. Only an eligible Iceland location was requested. Python startup, transfer and polling are included in time to ready. The individual measurements overlap.

| Observation | Seconds |
|---|---:|
| Command reservation through ready polling | 389.43 |
| Layer reads, verification and extraction | 319.67 |
| Restore 22 project files | 3.82 |
| Editor startup | 24.51 |
| First draft capture on worker | 1.88 |
| Capture CLI including transfer to laptop | 6.64 |
| Movie Render Queue | 6.48 |
| Render CLI including encoding and transfer | 14.51 |
| Reservation through verified deletion | 459.42 |

The previous EUR-IS-1 engine extraction took 539.28 s. This run took about 41 percent less time for extraction. It was a different lease. Cache state, host speed and load were uncontrolled. Do not promise this saving on another machine. The earlier 539.28 s excludes provisioning and launch.

The status and inspect commands identified matching engine version, scene, actors and asset paths. The returned still showed the gold dial and a blue speaker. The five-second H.264 file passed silent QC. Frames 0, 75 and 149 showed the expected orbit. Decoded comparison against the earlier Iceland recovery gave mean SSIM 0.995553 across 150 frames, minimum 0.992953 at frame 0. The CLI verified media hashes. Stop terminated the disposable worker and the account list was empty.

## Operating limits

At $0.89 per GPU hour and $0.10 per GB per month for temporary disk, the controller reserved $0.457 per 30 minute attempt using a conservative 28 day month. Cancelled and successful attempts were estimated at $0.224 and $0.117. Billing returned no records immediately after cleanup. Keep these separate from posted costs, persistent volume charges and requests. See [Runpod pricing](https://docs.runpod.io/pods/pricing) and [global storage](https://docs.runpod.io/storage/globalvolume/overview).

Use the successful worker for a group of previews. Keep the approved source and independent project backup. Lost-create recovery and mismatched limits have offline tests. Idle expiry after a client disconnect and provider failure during deletion still need live validation. Cloud replay of this example cannot replace a local editor for an arbitrary project or unsupported plugin.

## Review checks, 15 December 2026

A paginated list alone leaves a race when Blender and Unreal start simultaneously. Both managed launchers now take scratch/studio-allocation.lock before listing and creating a worker. Their ledgers and spending limits remain separate. This coordinates a single checkout only. Offline tests hold the shared lock and verify that both launchers refuse a second allocation before any provider request.

The deadline check now compares timezone-aware instants including during lost-response recovery. Equivalent UTC spellings and explicit offsets pass. Missing offsets, malformed values and different instants fail. Cancellation clears its marker when the startup controller unwinds. The worker bundle and shell launcher use unreal_controller.py. Rebuild old bundles before running the new controller. These revisions were tested offline without a fresh GPU lease.
