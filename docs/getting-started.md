# Getting Started with Sakura Bonsai

Sakura Bonsai can be used in three ways (or previewed immediately in the **[Live Interactive Browser Demo](https://gitomii404.github.io/sakura-bonsai/)**):
1. **GitHub Profile README Action** (daily automatic updates)
2. **Command-Line Interface (`sakura-bonsai`)**
3. **Python Library (`sakura_bonsai`)**

---

## 1. GitHub Profile README (Recommended)

Your GitHub profile README lives in a special repository named `<your-username>/<your-username>`.

### Step 1: Enable Workflow Write Permissions (and Private Contribs if Needed)
In your `<your-username>/<your-username>` repository:
1. Go to **Settings → Actions → General**.
2. Under **Workflow permissions**, select **Read and write permissions** and click **Save**.
3. *(Optional)* If you commit primarily to private repositories, enable **Include private contributions on my profile** in your GitHub profile settings (or pass a `read:user` PAT via repository secrets as `github_token`).

### Step 2: Create the Workflow File
Create `.github/workflows/bonsai.yml` in `<your-username>/<your-username>`:

```yaml
name: Sakura Bonsai Daily Update

on:
  schedule:
    # Runs daily at 00:30 UTC
    - cron: "30 0 * * *"
  workflow_dispatch:

permissions:
  contents: write

concurrency: bonsai

jobs:
  bonsai:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout profile repository
        uses: actions/checkout@v4

      - name: Generate Sakura Bonsai
        uses: GitOmii404/sakura-bonsai@v1
        with:
          user: ${{ github.repository_owner }}
          github_token: ${{ secrets.GITHUB_TOKEN }}
          output_dir: bonsai
          theme: Tokoname
          bg: transparent
          scale: 0.52
          frames: 66
          fps: 5

      - name: Commit and push the updated bonsai
        shell: bash
        run: |
          git add bonsai/bonsai.gif
          if git diff --cached --quiet; then
            echo "The bonsai is unchanged; nothing to commit."
            exit 0
          fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git commit --quiet --message "bonsai: nurture the daily bonsai"
          git push --quiet
```

See also [`examples/bonsai.yml`](../examples/bonsai.yml).

### Step 3: Run Once & Embed in Your Profile `README.md`
1. Open the **Actions** tab → select **Sakura Bonsai Daily Update** → click **Run workflow**.
2. Once finished, add the generated GIF to your profile `README.md`:

```markdown
<p align="center">
  <img src="./bonsai/bonsai.gif" alt="My Sakura Bonsai" width="480" />
</p>
```

### Action Inputs Reference

| Input | Default | Description |
| :--- | :--- | :--- |
| `user` | `${{ github.repository_owner }}` | GitHub username to fetch stats for |
| `github_token` | `${{ github.token }}` | GitHub token for querying GraphQL/REST API |
| `output_dir` | `bonsai` | Output directory where `bonsai.gif` is written |
| `theme` | `Tokoname` | Pot theme (`Tokoname`, `Natural`, `Dark`, `Python`, `JavaScript`, `Rust`, `Go`, `Java`) |
| `pack` | `default` | Art pack (`default`, `code`, `minimal`, or path to custom pack) |
| `bg` | `transparent` | Background style (`transparent`, `dark` (`#0d1117`), `light`). Using `dark`/`light` enables XOR delta compression so you can raise `scale: 0.75` and `frames: 108` under ~3 MB |
| `scale` | `0.52` | Resolution scale factor (`0.5` – `1.0`) |
| `frames` | `66` | Number of animation frames in looping GIF |
| `fps` | `5` | Playback framerate (`5` fps × `66` frames = `13.2s` loop) |
| `festive` | `""` | Fairy lights override (`true`, `false`, or empty for auto Dec 1 – Jan 6) |

**Outputs**: `gif_path` — relative path to the generated GIF (e.g. `bonsai/bonsai.gif`).

---

## 2. Command-Line Interface (`sakura-bonsai`)

### Install

```bash
pip install git+https://github.com/GitOmii404/sakura-bonsai.git
```

Or install from source:

```bash
git clone https://github.com/GitOmii404/sakura-bonsai.git
cd sakura-bonsai
pip install .
```

### Commands

```bash
# Render an animated GIF from live GitHub stats
sakura-bonsai render --user GitOmii404 --output bonsai.gif

# Render with manual stats (offline / testing)
sakura-bonsai render --user demo --contrib 900 --streak 45 --bg transparent --scale 0.75 --output bonsai.gif

# Render a still PNG snapshot
sakura-bonsai render --user GitOmii404 --still --output bonsai.png

# Inspect fetched GitHub stats as JSON
sakura-bonsai collect --user GitOmii404

# Generate all 4 seasonal sample GIFs
sakura-bonsai demo --dir examples
```

Prebuilt native **C++17** binaries (`sakura-bonsai`) are also attached on the [Releases page](https://github.com/GitOmii404/sakura-bonsai/releases).

---

## 3. Python Library

```python
from sakura_bonsai import BonsaiState, GitHubCollector, render_bonsai_gif

# Option A: Fetch real GitHub stats
stats = GitHubCollector(token="ghp_...").collect("GitOmii404")
state = BonsaiState(
    username="GitOmii404",
    contrib=stats["contrib"],
    streak=stats["streak"],
    inactive=stats["inactive"],
    theme="Tokoname",
    scale=0.75,
)

# Option B: Use custom metrics directly
state = BonsaiState(username="demo", contrib=900, streak=60, frames=64, fps=10)

render_bonsai_gif(state, "bonsai.gif")
```

For custom artwork and decoupled procedural themes, see [`ASSETS.md`](../ASSETS.md).
