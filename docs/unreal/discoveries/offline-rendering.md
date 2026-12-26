# What can move from the studio to offline rendering?

> **Older page.** It was written before the rented trials. Live results are in the [private reference](runpod-reference.md), the [second host](second-host.md) and [two workers](concurrent-delivery.md). The test counts are from that day.

18 December 2026, main 39c46c7. Repository review and offline regression check. No editor or rental started in this review.

| Evidence | Implication for the [project](../../projects/unreal-rendering/SPEC.md) |
| --- | --- |
| [Linux stage](linux-stage.md) recorded 555.97 s to restore the private engine and 8.079 s in Movie Render Queue for 150 primitive frames at 960 by 540. [Image staging](epic-images.md) records failed direct pulls. | Measure staging separately and reuse a warm editor within a fixed lease. This one timing cannot predict a feature film. |
| [HD ranges](hd-ranges.md) groups repeated cameras. [Linear EXR](linear-exr.md) kept 150 of 186 local frames. | Count selected story frames once. Charge for all handles and gaps. Repeat the chart on Linux before splitting work. |
| tools/unreal_benchmark.py reports file changes. tools/unreal_snapshot.py supports private stage restore. | Verify a clean restore of the exact fixture. A delta report alone cannot restore a project. |
| tools/blender_state.py imports RenderJob from blender_job. tools/blender_queue.py depends on Blender leases and storage. [Supervised release](../../projects/cloud-rendering/FINAL.md) limits worker inputs to approved public Cycles scenes. | Borrow journal and publication tests. Keep engine access and work identity separate. No Unreal provider qualifies through Blender testing. |

Reproduce from the root with the repository Python environment.

```sh
.venv/bin/python -m unittest discover -s tests/python -p 'test_unreal*.py'
```

180 tests, 174 passed and six skipped. No new runtime evidence for exposure, temporal continuity, provider eligibility or concurrent use. The [studio specification](../../unreal-cloud-studio.md) retains the second host checks. See [Epic's private container guide](https://dev.epicgames.com/documentation/unreal-engine/quick-start-guide-for-using-container-images-in-unreal-engine) for the staging route.

## Controller without an editor

18 December 2026, 94800de. Repeating the command above with -v after local Unreal removal gave the same 174 passes. One test requires a running disposable editor, one requires GNU tar, two require OpenEXR and two require OpenColorIO. These skips leave live rendering and optional format checks unverified here. Run planning and simulated recovery locally before staging a private Linux reference.

## Planning without the editor

18 December 2026, U1 on c2cffd9. [Reproduce the dry run](../../projects/unreal-rendering/benchmarks/README.md#u1-offline-exercise). The 92 to 100 insert maps to native frames 92 through 99 and returned indices 6 through 13. Reusing the wide setup also renders eight unused frames. A second worker saves 150 modelled seconds but adds another staging bill in this example. This is arithmetic on a synthetic recipe. See the [provider screen](../../projects/unreal-rendering/benchmarks/providers.md) for deployment uncertainties. Verify real output and staging separately.

## Restart at the publication boundary

18 December 2026, U3 based on 7f6dbe7, macOS Python 3.12. [Rehearsal and regression commands](../../projects/unreal-rendering/RECOVERY.md). A forced child exit after rename left a valid sequence file and an unacknowledged SQLite lease. Reconcile the controller's unique output before expiring that lease. The next process retained the file and finished three setups in three attempts. A separate test damaged one result and removed another. Only those two were retried. These observations cover synthetic sequences and local process death only. The Blender queue tests initially failed because the sandbox denied local socket binding. All 47 related checks passed with loopback access.
