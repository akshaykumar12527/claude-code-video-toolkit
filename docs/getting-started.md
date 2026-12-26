# Getting Started

This guide will help you create your first video using the agent-video-toolkit.

## Prerequisites

### Minimum (renders videos immediately)

- [Node.js](https://nodejs.org/) 22+ (24 LTS recommended) — that's it

### Optional: AI Voiceover

| Provider | Cost | Setup |
|----------|------|-------|
| Qwen3-TTS | About a cent a minute on your own cloud GPU | A Modal account (recommended) or RunPod; `/setup` deploys it |
| Qwen3-TTS on your Mac | Free, offline, clones a recording you have permission to use | Apple silicon and a 1.6 GiB model: [local voice cloning](voiceover.md#local-voice-cloning-on-apple-silicon) |
| ElevenLabs | Pay-per-use | API key in `.env` |

### Optional: Full Toolkit

- [uv](https://docs.astral.sh/uv/), which installs Python 3.10 or later for you: for audio tools, image editing, upscaling
- [FFmpeg](https://ffmpeg.org/) — for media conversion and compression
- [Modal account](https://modal.com/) (recommended) or [RunPod account](https://runpod.io/): for cloud GPU processing (TTS, images, music, talking heads; video clips are Modal only)
- [ElevenLabs API key](https://elevenlabs.io/) — for premium AI voices
- [Blender](blender.md), [Manim](manim.md) and [Unreal Engine](unreal-cloud-studio.md): each only for the videos that use it. Manim and Unreal are experimental

## Your First Video in 2 Minutes

```bash
cd examples/hello-world
npm install
npm run studio    # Preview in browser
npm run render    # Export MP4
```

No API keys needed. Edit `src/config/sprint-config.ts` to customize content.

## Full Setup (for AI Tools)

> This is optional — you can render videos with just Node.js installed.

1. **Clone the repository**
   ```bash
   git clone https://github.com/digitalsamba/agent-video-toolkit.git
   cd agent-video-toolkit
   ```

2. **Install Python dependencies with [uv](https://docs.astral.sh/uv/)**
   ```bash
   # Install uv if you don't have it:
   #   macOS/Linux:  curl -LsSf https://astral.sh/uv/install.sh | sh
   #   Windows:      powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
   uv sync
   ```
   This creates `.venv/` and installs every locked dependency in one step — no manual
   virtualenv or pip required. Run any Python tool through the environment with
   `uv run tools/<tool>.py` (no activation needed). Optional extras:
   ```bash
   uv sync --extra whisper   # burned karaoke captions (heavy, pulls in torch)
   uv sync --extra modal     # Modal CLI for self-hosted cloud GPU
   ```

3. **Start Claude Code and run the setup wizard**
   ```bash
   claude
   ```
   Then type `/setup` — this walks you through configuring cloud GPU, file transfer, and voice in about 5 minutes. Most features are free:
   - **Cloudflare R2**: Free (10GB storage, zero egress)
   - **Modal**: $30/month free compute on Starter plan
   - **Qwen3-TTS**: Free AI voiceovers (runs on your Modal compute)

   Or configure manually: `cp .env.example .env` and edit with your API keys.

## Optional: Agent Setup (Codex, Kiro, OpenCode, MCP)

If you use a coding agent other than Claude Code, `scripts/setup_agent.py` checks local prerequisites, detects installed agent CLIs, and configures Codex, Kiro, OpenCode or a generic stdio MCP client from one command:

```bash
uv run scripts/setup_agent.py --detect
uv run scripts/setup_agent.py --agent codex --force
uv run scripts/setup_agent.py --agent kiro --force
uv run scripts/setup_agent.py --agent opencode --target /path/to/workdir
uv run scripts/setup_agent.py --agent mcp
uv run scripts/setup_agent.py --agent mcp --target /path/to/mcp.json --force
```

Use `--dry-run` first to see what would change. Without `--force` the script creates new files, and stops at one that already exists and differs, showing the change. `--force` applies everything at once, with no question asked, and `--reset` needs it too. A reset removes the entry named `toolkit` (`agent-video-toolkit` for MCP, or your `--server-name`) from an OpenCode or MCP config even if you wrote it yourself, with OpenCode's permissions for its video tools. Of the skills it removes only those that still match what this checkout installs. Your own skills, edited ones and those from another toolkit version are kept and listed. For OpenCode, merging into a file you already have adds only the toolkit's server and its own tool permissions, with submit, cancel and resume denied unless you pass `--allow-submit`. Use `--json` for machine-readable output. Prerequisite checks only report what is installed; installing Node, `uv` or FFmpeg stays with you.

What each one installs, how to refresh it after `CLAUDE.md` changes and how to remove it: [Codex](codex.md), [Kiro CLI](kiro.md) and [OpenCode](opencode.md). The older `scripts/migrate_to_codex.py` and `scripts/migrate_to_kiro.py` still work on their own.

## Your First Video

The easiest way to create a video is using the `/video` command:

```
/video
```

This unified command will:
1. Scan for existing projects (or start fresh if none found)
2. Let you choose a template (Sprint Review, Product Demo and others)
3. Let you choose a brand (or create one with `/brand`)
4. Gather your content (paste notes, provide URLs, or describe what you want)
5. Plan scenes interactively with your input
6. Create a project in `projects/` with all scaffolding ready

## Manual Project Creation

If you prefer manual setup:

1. **Copy a template**
   ```bash
   cp -r templates/sprint-review projects/my-video
   cd projects/my-video
   npm install
   ```

2. **Edit the config**
   Edit `src/config/sprint-config.ts` with your content.

3. **Add demo videos**
   Place `.mp4` files in `public/demos/`

4. **Preview**
   ```bash
   npm run studio
   ```

5. **Render**
   ```bash
   npm run render
   ```

## Available Commands

| Command | Description |
|---------|-------------|
| `/setup` | First-time setup - cloud GPU, file transfer, voice, prerequisites |
| `/video` | Video projects - list, resume, or create new |
| `/scene-review` | Scene-by-scene review in Remotion Studio |
| `/design` | Set a video's design direction (design.md) from a design source, refine a scene, or critique the render |
| `/brand` | Brand profiles - list, edit, or create new |
| `/template` | List available templates or create new ones |
| `/record-demo` | Record browser interactions with Playwright |
| `/generate-voiceover` | Generate AI voiceover from script (supports per-scene mode) |
| `/voice-clone` | Record, test and save a cloned voice to a brand |
| `/redub` | Redub existing video with a different voice |
| `/thumbnail` | Compare thumbnail candidates with their titles at phone size |
| `/publish` | Publish a finished video to YouTube |
| `/skills` | List installed skills or create new ones |
| `/contribute` | Share improvements - issues, PRs, examples |
| `/versions` | Check dependency versions and toolkit updates |

## Project Structure

After creating a project, you'll have:

```
projects/my-video/
├── project.json           # Project state (phase, scenes, assets)
├── CLAUDE.md              # Auto-generated status for Claude Code
├── VOICEOVER-SCRIPT.md    # Narration script with asset markers
├── src/
│   ├── config/
│   │   ├── sprint-config.ts  # Your video content (or demo-config.ts)
│   │   ├── brand.ts          # Brand colors/fonts (auto-generated)
│   │   └── theme.ts
│   └── components/
├── public/
│   ├── demos/      # Your demo videos
│   ├── audio/      # Voiceovers, music, SFX
│   └── images/     # Logo, screenshots
└── package.json
```

## Multi-Session Workflow

Projects can span multiple Claude Code sessions. The `/video` command tracks progress:

```
/video
```

When you have existing projects, you'll see:

```
Found 2 video projects:

  1. **my-release-video** (sprint-review)
     Phase: assets - 2/5 demos recorded
     Last worked: 2 days ago

  2. **product-launch** (product-demo)
     Phase: audio - voiceover needed
     Last worked: 5 days ago

Which project? (or 'new' for a new project)
```

### Project Phases

| Phase | Description |
|-------|-------------|
| `planning` | Defining scenes, writing script |
| `assets` | Recording demos, gathering materials |
| `review` | Scene-by-scene review in Remotion Studio (`/scene-review`) |
| `audio` | Generating voiceover, music |
| `editing` | Adjusting timing, previewing |
| `rendering` | Final render in progress |
| `complete` | Done |

## Next Steps

- [Creating Templates](./creating-templates.md) - Build custom video structures
- [Creating Brands](./creating-brands.md) - Define visual identity
- [Everything in the toolkit](./features.md) - Every command, template and tool
- [Thumbnails](./thumbnails.md) - Compare candidates before you publish
