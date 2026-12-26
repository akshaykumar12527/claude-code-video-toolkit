# Risk register

Initial qualitative ratings on 2026-12-17. All remain open until mitigations have evidence.

| ID | Risk | Likelihood | Impact | Mitigation | Task |
|---|---|---|---|---|---|
| R01 | API drift | Medium | High | Pin contracts, replay responses, reject missing fields | CR-ARCH-002 |
| R02 | Stale prices or delayed charges | High | High | Expire quotes, hold reservations through settlement | CR-COST-001 |
| R03 | Stock loss | High | Medium | Requote and cap queue time, approved fallback only | CR-SCHED-002 |
| R04 | Disappearing worker | High | High | Lease generations and immediate durable upload | CR-SCHED-001 |
| R05 | Repeated transfers or retained disk | Medium | High | Model both directions, cache and verify deletion | CR-STOR-002 |
| R06 | VRAM exhaustion | Medium | High | Measure peak with headroom and reject undersized devices | CR-WORK-001 |
| R07 | Incompatible build or GPU driver | Medium | High | Pin image and check Cycles backend before accepting work | CR-WORK-001 |
| R08 | Different camera, denoising or temporal artefacts | Medium | High | Final settings hash, golden frames, adjacent playback | CR-TEST-001 |
| R09 | Private content or credentials exposed | Medium | Critical | Deny unapproved placement, scoped URLs, redaction tests | CR-SEC-001 |
| R10 | Lost create response or failed deletion | Medium | Critical | Durable intent, independent timer, paginated audit, block spend | CR-RUN-002 |
| R11 | Excess infrastructure | Medium | Medium | One controller, measure before adding storage or services | CR-ARCH-002 |
| R12 | Duplicate or malicious result | Medium | High | Bound decoding, controller-only publication, trusted spot checks | CR-CORE-003 |
| R13 | Unbaked dynamics | Medium | High | Reject sequential inputs and check shuffled renders | CR-STOR-001 |
| R14 | Existing tests depend on local GPU access | High | Medium | Separate host contracts from clean Blender integration tests | CR-TEST-001 |
| R15 | Animated exposure fails static final checks after allocation | Observed | High | Verify resolved frame settings before dispatch and bind them to cache identity | CR-CORE-004 |
| R16 | TLS upload interruption loses the rest of a batch | Observed | High | Bounded conditional retries, keep prior outputs and test requeue of outstanding frames | CR-SAL-002 |

## Live transfer observation

R20. Late writes after instance removal. Observed in the Vast trial. High impact for private data. CR-STOR-003 covers restart and repeat cleanup. CR-STOR-006 runs due sweeps before dispatch and supports a bounded final wait. Scheduling while offline, legacy staging and input retention remain open under CR-TEST-010. Restrict keys to the attempt, keep the lease fenced, and repeat deletion and listings after signed links expire. Until then use public inputs only.

## Trust and placement

Before upload classify assets, including faces, voices, metadata and embedded files. Default deny. Record approved provider, cloud class, region, retention, rights and manifest. Check processing terms, subprocessors, transfer arrangements, deletion and any required GDPR review with the project owner. Include storage, logs and backups in placement checks. Block sensitive runs if placement cannot be enforced.

Managed services still handle plaintext. A consumer or marketplace host may observe inputs and executable state or forge results. Signed URLs limit scope and duration only. Use public fixtures for those trials. Separate credentials per controller, disable public fallbacks, scrub query strings and headers and never put secrets in images, logs or job JSON. Expire grants on cancellation and reconcile staged objects.

R21. The standard controller and watchdog share a machine and credentials. D52 verified independent cleanup in a private harness while the emergency supervisor stayed online. Medium likelihood, high impact. A network or host outage can disable both. Keep CR-TEST-004 supervised, retain the receipt and budget hold, and check inventory from another machine if necessary. Test independent expiry before any unattended fleet. D54 verified one supervised Salad teardown after removal of the disposable primary. Loss before receipt handoff and routine fleet recovery remain open under CR-TEST-010.

R17. An uncertain request can exhaust cleanup retries without a provider ID. Observed on Vast, high impact. Keep the hold and block new Vast rentals pending CR-TEST-010. CR-VAST-002 closed under D75 after repeated checks found no current rental. Historical acceptance remains unknown. Preserve the hold and reopen CR-VAST-002 for new evidence during CR-COST-007.

R18. Stale recovery copies may omit a worker or show an obsolete receipt. Medium likelihood and high impact. CR-TEST-005 demonstrated receipt-based refusal offline. Require independent inventory review and prevent concurrent dispatch from the original host. CR-STOR-005 checks a single local copy and its digest. Restrict access to all copies and check the digest before opening. A real off-host recovery path remains open under CR-TEST-010.

R19. An omitted journal or a reused bucket name can misidentify shared assets. Medium likelihood, high impact. CR-STOR-007 and CR-STOR-008 require original storage context and a manual review of all users of the cache. Retention reports cannot authorise deletion. Open.
