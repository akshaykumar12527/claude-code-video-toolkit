# Optional Blender cloud providers

Local rendering needs no cloud account. Skip every section below to work locally. For a CPU reference, use the [local batch example](../OPERATIONS.md). Listing provider capabilities is offline and reads no credentials.

```sh
uv run tools/blender_render.py batch providers
```

Choose only the service you want. Setup never authorises spending or sharing assets. Keep credentials on the controller. Never paste keys into chat, pass them as command arguments, or include them in a scene, screenshot or PR.

## RunPod

Create a [restricted key](https://docs.runpod.io/get-started/credentials) with catalog read access. Set RUNPOD_API_KEY in the root .env or the process environment. Keep Pod write access disabled for discovery. Check the current Secure quote without creating a Pod.

```sh
uv run tools/blender_session.py quote --gpu 4090 --max-seconds 600
```

The [studio guide](../../../blender-cloud-studio.md) covers SSH, image pinning, spend approval, cleanup and delayed receipts. Community is a separate opt-in public trial.

## Modal

For CLI access use the optional Modal extra. Authenticate in your browser and check the active profile locally. The profile list may contain account names.

```sh
uv run --extra modal modal setup
uv run --extra modal modal profile list
```

Keep the local profile file private. On macOS or Linux, if the SDK warns about permissions on your own default profile, restrict access with `chmod 600 ~/.modal.toml`. Never include the file in a scene or backup journal.

The [Modal guide](../../../modal-setup.md) also covers deployed web endpoints. Skip deployment and proxy tokens for this profile check. The Blender function is experimental.

## Vast.ai and SaladCloud

Each provider works independently. Use process environment variables or a private .env.cloud.local file in the repository root. Process variables take precedence, even when empty. These marketplace checks leave the ordinary .env alone. The following macOS and Linux commands create or secure the ignored file without overwriting existing entries.

```sh
(umask 077 && touch .env.cloud.local)
chmod 600 .env.cloud.local
git check-ignore .env.cloud.local
```

Check that Git prints the filename before editing. Add only the fields you need using a local editor. Do not source the file as shell code.

### Vast.ai

Create a [scoped API key](https://docs.vast.ai/guides/reference/api-keys) for offer search. Keep billing, key management and instance writes disabled. Set VAST_API_KEY to the raw key. Run the first command to check local settings. The second explicitly requests a read-only [offer search](https://docs.vast.ai/api-reference/search/search-offers).

```sh
uv run tools/blender_render.py batch preflight vast
uv run tools/blender_render.py batch preflight vast --live
```

The sample covers up to 50 verified on-demand offers for one RTX 4090, reliability at least 0.99 and 30 GB storage. An empty sample has null prices. Check bandwidth and disk terms before comparing offers.

### SaladCloud

1. In the [portal](https://portal.salad.com/) click your profile at top right, then **API Access**. Copy the user key alone into SALAD_API_KEY. The [Container Engine key](https://docs.salad.com/general/tutorials/build-with-ai-agents) can access every organisation available to its user. Prefer a dedicated member. AI Gateway tokens do not work here.
2. Select your organisation and project. Copy the short URL names. For a path containing `/organizations/my-studio/projects/default/`, the entries would be as follows. Check the actual project name even when the display label reads Default.

```dotenv
SALAD_ORGANIZATION=my-studio
SALAD_PROJECT=default
```

3. Check settings locally, then optionally verify access and pricing.

```sh
uv run tools/blender_render.py batch preflight salad
uv run tools/blender_render.py batch preflight salad --live
```

Live mode reads organisation quotas, checks project container-list access and queries the desktop 24 GB RTX 4090 class with 2 vCPU, 16384 MiB RAM and default storage across locations. [GPU availability](https://docs.salad.com/reference/saladcloud-api/organizations/get-gpu-availability) uses a read-only POST. Counts can overlap across tiers. Zero stock is a valid result.

### Optional Salad recovery access

Only use this check on a trusted controller before an approved exercise. Ordinary Salad preflight and rendering need no recovery key. [Salad key scope](https://docs.salad.com/general/tutorials/build-with-ai-agents) follows the user across organisations. The provider documents one key per user. Rotating the primary key would disrupt existing clients.

1. Invite a dedicated member to the test organisation only. Check the member's access in the portal. Use an isolated organisation if other projects there are sensitive.
2. As that member, open **API Access**. Set SALAD_RECOVERY_API_KEY temporarily in the trusted controller's private environment or mode 600 .env.cloud.local. Keep the existing primary key and project slugs. Keep keys out of command arguments, chat and GPU containers. Never copy the controller settings file to a recovery host.
3. Run the first command offline. It rejects missing fields, invalid slugs and identical key values. The second command makes separate read-only requests to the configured project. It stops on the first failure, incomplete inventory or any existing group. Check an occupied project with the [inventory audit](../OPERATIONS.md#audit-marketplace-resources) before taking action.

```sh
uv run tools/blender_render.py batch preflight salad --recovery
uv run tools/blender_render.py batch preflight salad --recovery --live
```

A successful live check confirms that both keys could list the empty project. Verify account ownership, organisation scope and teardown permissions independently. The check cannot establish those facts, fence a controller or authorise a rental. Remove the temporary recovery setting after the exercise. Keep the recovery credential under separate operator control.

### Optional Vast recovery access

Ordinary Vast discovery and rendering do not use VAST_RECOVERY_API_KEY. For the supervised read check, create a second [scoped key](https://docs.vast.ai/guides/reference/api-keys) under the same Vast user. Enable only user_read and instance_read for this check. See the [permission groups](https://docs.vast.ai/cli/permissions). A search-only key cannot run the check. Keep write, key management and billing permissions disabled on the second key.

Set VAST_RECOVERY_API_KEY temporarily in the trusted controller environment or private mode 600 .env.cloud.local file. Keep VAST_API_KEY unchanged. Never share keys in chat, arguments or project files. Use the first command for local checks. The second compares numeric IDs from the [current user lookup](https://docs.vast.ai/cli/reference/show-user) used by the [official CLI](https://github.com/vast-ai/vast-python/blob/master/vast.py) and checks both [instance inventories](https://docs.vast.ai/api-reference/instances/show-instances).

```sh
uv run tools/blender_render.py batch preflight vast --recovery
uv run tools/blender_render.py batch preflight vast --recovery --live
```

The account response can contain private fields. Avoid HTTP logging. The tool reports same_account only after both IDs agree and both inventories are complete and empty. Occupied accounts require the ordinary inventory audit. A successful read does not prove deletion authority or that two machines control the keys independently. Remove the temporary setting after the exercise. Do not copy it to the checkpoint receiver.

## Troubleshooting

Both preflight commands print JSON and exit with 2 on failure. Offline success only confirms the expected fields and slug format. Live success confirms read access at that time. Neither checks the balance, grants deployment permission or reserves capacity. No image or project assets are sent.

* Missing field names indicate what to add. Check for empty environment variables overriding the file.
* HTTP 401 on Salad quotas happens before project lookup. Check the user key and remove any Bearer prefix. For project access errors check membership and URL names against the [API quickstart](https://docs.salad.com/container-engine/tutorials/quickstart-api).
* For HTTP 403 check the selected key's permissions. For HTTP 429 wait before trying again. Redirects are rejected. The checks use direct HTTPS without environment proxy settings.
## Compare configured accounts

Use `uv run tools/blender_render.py batch gpus --live --providers salad vast` to check just the two marketplaces. Remove the filter for all configured catalogues. RunPod Secure and Community share RUNPOD_API_KEY through the toolkit's existing .env loader. The catalogue output omits account and offer IDs. Modal proxy credentials do not establish an available GPU or a current rate. Use an offline offer file for Modal. See [selection](../OPERATIONS.md).
