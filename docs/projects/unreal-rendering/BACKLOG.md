# Unreal work and acceptance

Each U number is a phase and a stable task. Track evidence and PR references here as each goal lands. Pending entries have no execution evidence yet.

## U0  Inventory

DONE P0. No dependencies. [Review](../../unreal/discoveries/offline-rendering.md) at 39c46c7 identifies existing paths, gaps and timing limits. Baseline 174 passed, six skipped. Scope and gates recorded in SPEC.md and RELEASE.md.

## U1  Offline shot plan

DONE P0 after U0. Extend tools/unreal_benchmark.py and test_unreal_ranges.py. Screen Vast, Salad and Modal against RunPod using dated official sources before any rentals. Record deployment rights, trust, graphics, disk, private staging, shutdown and candidate prices under benchmarks. Flag unknowns. Model one versus two workers with user-supplied rates and staging times, including duplicated costs and the longest assigned workload. Test a case where adding a worker loses. Produce a documented dry run with JSON and a readable summary. Use the existing wide, insert and return example in [HD ranges](../../unreal/discoveries/hd-ranges.md).

Pass when all 300 story indices map once, the eight selected insert frames use the correct offsets, and handles and unused frames are priced separately. Test invalid cuts, missing dependencies, unsafe history, bounds and snapshot drift. Swapping provider preferences must preserve render identity. Run without editor, credentials, network or billing. Evidence in the [dry run](benchmarks/README.md#u1-offline-exercise), [screen](benchmarks/providers.md) and six ShotPlan tests. Suite ran 186 tests, 180 passed, six skipped.

## U2  Private Linux reference

DONE P0 after U3. Use tools/unreal_cloud.py, tools/unreal_remote.py, tools/unreal_controller.py, tools/unreal_snapshot.py and lib/unreal_studio/edit.py. Freeze a restorable synthetic take and the [benchmark protocol](benchmarks/README.md). Use RunPod for the matched serial baseline. Reuse any existing evidence that meets every fixture and accounting check. Skip generic engine smoke trials. Prepare the scripts, fixture recipe and validators offline. Before staging anything, confirm private engine access, graphics support, transfer permissions, quote, caps, independent expiry and explicit approval. Build the fixture on the worker from reviewed inputs. Preserve the verified snapshot and reference outputs in approved private storage before teardown. Verify deletion and reconcile costs. Check optional test dependencies and explain skips.

Pass with a clean restore, repeated cold and warm renders, chart results, exact edit mapping and decoded movie with sync checks. Compare full sequences with trimmed renders across all three cuts. Establish tolerances before testing a different host. Document any preset or setup that must stay on one machine. See the [live comparison](../../unreal/discoveries/runpod-reference.md) and [trial data](benchmarks/results/runpod-u2.json). Two fresh restores, two warm repeats and one full comparison passed. 205 offline tests passed, two skipped. Pod deletion verified. Posted USD 0.305750.

## U3  Recovery without rentals

DONE P0 after U1. Exercise the SPEC journal through the Unreal controller and simulated adapters. Review tools/blender_state.py, tools/blender_budget.py and tools/blender_queue.py before extracting any shared function. Add tests under tests/python.

Pass with two fake workers, process restart between publication and journal update, expired and duplicate leases, corrupt or missing output, GPU failure, cancellation, retry exhaustion, budget refusal and failed cleanup. Preserve valid setup hashes and reject stale publication. Verify no real start or transfer. Run affected Blender tests. [Reproduction and limits](RECOVERY.md). Ten recovery tests passed in tests/python/test_unreal_recovery.py, including subprocess death, stale delivery and blocked cleanup. Unreal suite 190 passed and six skipped. Blender state, budget and queue 47 passed.

## U4  Private Linux qualification

DONE P0 after U2 and U3. Use tools/unreal_cloud.py, tools/unreal_remote.py and the [Linux stage](../../unreal/discoveries/linux-stage.md). Record the private deployment decision, rights, quote, caps and shutdown protection before launch. Prefer the best eligible lower-cost candidate from U1. Measure its serial cost and time. If none qualifies, assess the economics of two RunPod hosts before seeking any fallback trial. Verify the host differs from U2 and restore its frozen fixture. The historical studio run cannot substitute for U2.

Pass the same edit, linear chart, exposure and seam checks. Repeat idle expiry, interrupted save and request loss on a disposable copy. Demonstrate cancellation, recovery from the last verified snapshot, resource audit and cost reconciliation. [U4 comparison and drills](../../unreal/discoveries/second-host.md) passed on a distinct Secure data centre. Both worker checks confirmed deletion. 211 offline tests passed and two skipped. Base c664ba7.

## U5  Supervised distribution

DONE P0 after U4. Extend tools/unreal_cloud.py and operator docs. Compare U2 serial RunPod, U4 serial candidate and two independently restored concurrent hosts on the same candidate provider. Reuse matched serial measurements. Follow the [comparison protocol](benchmarks/README.md). Record actual concurrent work. Interrupt one assignment, resume and review the delivered movie. Check cancellation separately.

Pass every [core release check](RELEASE.md), publish a sanitised report and document when to use a single host. [Operator steps](PAIR.md) rehearsed from a clean journal. [U5 report](../../unreal/discoveries/concurrent-delivery.md) and [evidence](benchmarks/results/runpod-u5.json) on the pair branch based on 11f8a6d. Two real sites overlapped. Recovered one lost assignment without replacing wide. Cancellation and both deletions verified. 220 Unreal passes, two environment skips, 73 affected Blender passes. Warm delivery faster but more expensive.

## U6  Provider decision

DONE P1 after U5. Update the U1 evidence matrix using U4 and U5 results. Reuse qualifying trials. Check current official documentation, eligible deployment terms, privacy, graphics support, disk, image access, lifecycle, price sources and teardown for each candidate. Rank eligible options using comparable measurements. Test unconfigured providers and refusals offline.

Pass the assessment with documented exclusions or a matched second provider trial through the same job path. Require approval and the release checks for any live qualification. If none qualifies, keep portability unproven and record the precise revisit conditions. [U6 findings](../../unreal/discoveries/provider-eligibility.md) on 5e3ec88 plus refusal checks. No alternative qualified.

## U7  Private cache and qualification

BLOCKED after U6. [U7 evidence](../../unreal/discoveries/vast-cache.md) on 944a644. Cache and catalogue tests passed. No suitable expiry, so live acceptance remains open. Reconcile receipts. Requote Vast Secure Cloud, RunPod Community and SaladCloud. Check deployment rights, placement, private cache staging, expiry and cleanup before renting. For a qualified route verify NVIDIA Vulkan before transfer and run the U2 fixture cold and warm with U4 recovery and accounting. Compare like transfers with Secure. Document any specific remaining blockers, budget, verification and conditions to reopen.

## U8  SaladCloud graphics

DONE after U7. [U8 graphics trial](../../unreal/discoveries/salad-vulkan.md) on 3676b50 plus the diagnostic and verifier changes. Four CPU controls passed. No hardware Vulkan device. [Record](benchmarks/results/salad-u8.json). Check exact GPU and disk capacity, provider shutdown, private staging and rendering support. If bounded, run a public offscreen Vulkan draw before considering private inputs. Require verified pixels, teardown, accounting and unchanged U2 visual identity for qualification. Record blockers and reproducible checks.

## U9  Warm session economics

DONE after U8. [U9 warm series](../../unreal/discoveries/warm-series.md) on 7548705 with study helpers. [Procedure](WARM.md) and [aggregate results](benchmarks/results/runpod-u9.json). On one supervised Secure lease render 60 consecutive HD shots in the same editor. Measure 10, 30 and 60 cumulatively. Restore once, reuse immutable inputs, return changed pixels and compare all selected frames with U2. Check editor and GPU memory, throughput, controller recovery, cuts, cues and deletion. Charge setup, transfer and recovery explicitly. Separate observed one-minute cost from projections for five and ten minutes.

## U10  Cinematic short

DONE after U9. [Rain Check](../../unreal/discoveries/rain-check.md) completed on 1ccebac with a private production script. Create a 30 second original short on RunPod Secure. Judge environment detail, lighting, reflections, depth of field, camera movement, editing, continuous ambience and music. Deliver HD and one matched native UHD shot. Measure production time and spending under the USD 10 new GPU limit.

## U11  Rain Check provider qualification

[U11 provider review](../../unreal/discoveries/rain-providers.md) DONE after U10 with documented exclusions. Matched alternative rendering remains blocked. Recheck Vast Secure, SaladCloud and RunPod Community. Verify the private cinematic reference and compare end to end costs. Require bounded spending, private placement, licence and graphics evidence before any matched trial. Record exclusions, reopening conditions and actual spend.

## U12  Rain Check realism

DONE after U11. [After the Storm](../../unreal/discoveries/after-the-storm.md) records the results and limits. Rebuild Rain Check with detailed environmental assets, physically based surfaces and lighting, improved wet reflections and simulated weather. Compare the same camera moves and edit with U10. Record visual limitations, timing, validation and costs.

## U13  Photorealistic environment

Production DONE. [Last Orders](../../unreal/discoveries/last-orders.md) records the unmet live action target. Compare six matched moves against U12. Test measured surface detail, moving fabric, steam and runoff, review Lumen against a local path traced opening, and judge whether the result could pass for live action. Target 30 seconds in HD plus a native UHD comparison. Record costs and limitations.

## U13b  Storefront refinement

DONE. [Shelter](../../unreal/discoveries/shelter.md) records the Fable review, interrupted delivery and remaining visual limits. Test an interior, aged timber, wet details, paper and more natural practicals against U13. Repeat the six moves and native UHD close shot if the tests improve.

## U14  The Atlantic Coast

DONE. [Súil](../../unreal/discoveries/atlantic.md) delivered the fictional headland in six moves at HD and native UHD with an original sound mix and paired comparison. Fable reviewed three rounds of frames. The live action target remains open.

Accept delivery when the HD film decodes to six 150 frame moves at 30 fps with continuous sound, the paired native UHD reveal matches the timing, the private archive verifies and the worker is gone. The additional full UHD master also matched the HD audio. Track photographic realism separately.

Follow up on the simulated second creation failure test. Give it a temporary lock and isolated state so it cannot collide with real provisioning. Check that the real ledger and lock are unchanged during the test.

## U15  The Borrowed Wind

DELIVERED. Follow a shearwater through a continuous 45 second coastal flight. Check the changing height of the bird against the waves, the scale of the cliffs and continuity at render boundaries. Deliver a native UHD master with continuous sound and a Discord copy. Record cost, limits and a review without briefing the reviewer on how the images were made.

[Delivery evidence](../../unreal/discoveries/borrowed-wind.md). The separate visual review remains blocked. Only send private frames to an external reviewer with explicit sharing permission. Both receipts posted for a combined USD 1.149953.

## U16  The Living Coast

DELIVERED. Six compositions over sixty seconds, native UHD at 24 fps. Start with a moving wildlife close up. Check continuous sound, real time cost, projection, archive and shutdown. USD 10 ceiling.

See [production evidence](../../unreal/discoveries/living-coast.md) for the clean animation, one minute reveal, process reel and ten second sample. The live action ambition remains open.

## U17  Gannet detail

DELIVERED. Review the eyes, neck, wings and foot contact in the U16 launch against a matched revision. Preserve the edit and check at delivery resolution. USD 10 ceiling.

See [matched results](../../unreal/discoveries/gannet.md). Fable preferred the revised takeoff in the final still comparison. The bird remains stylised.

## U18  Contact proof

DONE offline. A ten second shot of the existing test character picking up, carrying and setting down a mug. Detect a planted slip and a planted clip, correct one pose, preview it quickly and rebuild the same take. No GPU spend and no wildlife production.

See [carry results](../../blender/discoveries/carry-shot.md). Made in local Blender, since there is no local Unreal installation. Moving the action into Unreal remains open, as does an owner review at playback speed.

## U19  Oak wood

DELIVERED. One ten second 4K shot of an oak wood at dawn, all rendered in Unreal, to show what a short rental can do. USD 2 ceiling and at most two sessions. One was used.

See [Oak wood](../../unreal/discoveries/oak-wood.md) for timings, failures and limits. Deeper bark on near trunks, steadier sun shafts and sound remain open.

## U20  A cloaked walker

DELIVERED. One ten second 4K shot of a hooded, cloaked character walking into the U19 wood and laying a hand on a stone. USD 2 ceiling and at most two sessions.

See [A cloaked walker](../../unreal/discoveries/cloaked-walker.md) for measurements, failures and limits. Closer shots need a face that acts. Finer cloth inside Unreal, wool fibre and sound remain open.

## U21  A walk that passes for a person's

DONE offline. Find why the U20 walk looked stunted, try a recorded walk on the same character, and carry it through the stop, the hand on the stone and the cloak. No GPU spend.

See [A recorded walk](../../blender/discoveries/recorded-walk.md). Bending toes and other gaits remain open.

## U22  The recorded walk in Unreal

DELIVERED. The U20 shot again with the U21 walk and the foreground log moved out of the way. USD 2 ceiling and at most two sessions, one used.

See [In Unreal](../../blender/discoveries/recorded-walk.md#in-unreal). Wool fibre and steadier sun shafts remain open.

## U23  A cloak that hangs like wool

DELIVERED. The U22 shot with a gathered cloak and forest sound. USD 1 ceiling, one session.

See [Folds that stay](../../blender/cloth.md#folds-that-stay-when-the-figure-stops). Wool fibre, a finer sleeve and steadier sun shafts remain open.

## Season One

PAUSED on 21 December. Eight more one minute films were finished and uploaded. They are private with no release dates, and some captions and covers were still missing when it paused. See the [local production notes](../../unreal/discoveries/season-one.md).
