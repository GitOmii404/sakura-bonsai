# 🌸 Sakura Bonsai (`sakura-bonsai`)

> **A living, breathing GitHub activity bonsai tree for your profile README.**

<p align="center">
  <img src="examples/sample_spring.gif" width="480" alt="Sakura Bonsai Spring Animation" />
</p>

<p align="center">
  <a href="#github-action-quickstart"><img src="https://img.shields.io/badge/GitHub%20Action-v1-ff69b4?style=flat-square&logo=githubactions" alt="GitHub Action" /></a>
  <a href="#python-cli"><img src="https://img.shields.io/badge/Python-3.8%2B-blue?style=flat-square&logo=python" alt="Python 3.8+" /></a>
  <a href="#c-engine"><img src="https://img.shields.io/badge/C%2B%2B-17-00599C?style=flat-square&logo=c%2B%2B" alt="C++17" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-green?style=flat-square" alt="GPL-3.0 License" /></a>
</p>

---

## ✨ Features

- 🌿 **Activity-Driven Botanical Growth**: Branches, trunk girth, and roots mature with your total GitHub contributions (`Seedling` < 50, `Sapling` < 300, `Bonsai` ≥ 300).
- 🌸 **Four Dynamic Seasons (Strictly Real-World Calendar Sync)**:
  - Synchronizes automatically with real-world calendar months (`season: auto` cannot be overridden — your bonsai tree naturally matures through the year in real time).
  - **Spring (Mar–May)**: Soft cherry blossoms flutter on boughs while pink petals drift in the wind.
  - **Summer (Jun–Aug)**: Lush emerald leaves and hanging cherries flourish on the canopy.
  - **Autumn (Sep–Nov)**: Fiery crimson, blazing orange, and golden foliage carpet the pot.
  - **Winter (Dec–Feb)**: Pillowy snow mounds blanket the branches with crystalline snowflakes drifting down.
- 🏺 **Antique Weathered Tokoname Pot**:
  - Authentic Japanese terracotta ceramic finish with satin clay sheen.
  - Seamlessly sculpted Japanese arched feet.
  - Deep ground contact ambient occlusion shadow firmly seating the pot on any profile background.
- 🍃 **Wabi-Sabi Creeping Moss**:
  - Velvety moss cushions creep over the ceramic rim and front bevel, scaling dynamically with your commit streak (15+, 45+, 80+ days).
- 🕯️ **Dynamic Festive Fairy Lights (Dec 1 – Jan 6)**:
  - Twinkling multi-colored bulbs nestled on branches with electrical crackle arcs.
  - Real-time colored specular reflections cast onto the front ceramic rim bevel.
- ⚡ **Dual Engine**: High-fidelity procedural renderer in **Python** (Pillow) and ultra-fast native **C++17** executable.
- 🎨 **Pluggable Art Packs & Procedural Fallback**: Decoupled asset architecture. Run with the default art pack, load private/custom packs (`--pack ./my-pack`), or run in pure procedural code mode (`--pack code`) with zero external image dependencies. See [ASSETS.md](ASSETS.md) for details.
- 🌐 **Interactive Demo**: Live browser version included in `demo/index.html` (ready for GitHub Pages).

---

## 🚀 GitHub Action Quickstart

Display your live bonsai in your GitHub Profile README (the repository named `username/username`).

### 1. Create the Workflow File
In your profile repository, add `.github/workflows/bonsai.yml`:

```yaml
name: Sakura Bonsai

on:
  schedule:
    # Runs daily just after midnight UTC
    - cron: "30 0 * * *"
  workflow_dispatch:
  push:
    paths:
      - .github/workflows/bonsai.yml

permissions:
  contents: write

concurrency: bonsai

jobs:
  bonsai:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: GitOmii404/sakura-bonsai@v1
        with:
          user: ${{ github.repository_owner }}
          output_dir: bonsai
          theme: Tokoname   # Handcrafted antique terracotta pot
          bg: transparent   # Blends with GitHub dark & light themes
          scale: 0.75

      - name: Commit and push if updated
        shell: bash
        run: |
          git add bonsai/bonsai.gif
          if git diff --cached --quiet; then
            echo "Bonsai is thriving; nothing to commit."
            exit 0
          fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git commit --message "bonsai: nurture the daily bonsai"
          git push
```

### 2. Embed in your `README.md`
Add this markdown snippet to your profile `README.md`:

```markdown
<p align="center">
  <img src="bonsai/bonsai.gif" alt="My Living GitHub Sakura Bonsai" />
</p>
```

---

## 💻 Local CLI Usage

### Python CLI

```bash
# Clone the repository
git clone https://github.com/GitOmii404/sakura-bonsai.git
cd sakura-bonsai

# Install dependencies
pip install -r requirements.txt

# Render your profile's live bonsai
python -m sakura_bonsai.cli render --user GitOmii404 --output bonsai.gif

# Run in 100% procedural code mode (zero external image assets)
python -m sakura_bonsai.cli render --user GitOmii404 --pack code --output bonsai.gif

# Custom overrides
python -m sakura_bonsai.cli render --user GitOmii404 --contrib 1200 --streak 65 --output sakura.gif

# Export a single still high-resolution PNG
python -m sakura_bonsai.cli render --user GitOmii404 --still --output bonsai.png
```

### C++ Engine

```bash
cd cpp

# Compile with CMake
cmake -B build
cmake --build build --config Release

# Or compile directly with Makefile
make

# Run the C++ engine
./build/sakura-bonsai --user GitOmii404 --contrib 900 --streak 45 --output bonsai.gif
```

---

## 🎨 Action Inputs

| Input | Description | Default |
| :--- | :--- | :--- |
| `user` | GitHub username to track | `${{ github.repository_owner }}` |
| `github_token` | GitHub token for GraphQL API | `${{ github.token }}` |
| `output_dir` | Directory where `bonsai.gif` is saved | `bonsai` |
| `pack` | Art pack: `default`, `code`, `minimal`, or custom folder path | `default` |
| `theme` | `Tokoname`, `Natural`, `Dark` | `Tokoname` |
| `bg` | `transparent`, `dark`, or `light` | `transparent` |
| `scale` | Resolution scale factor (e.g. `0.75` for web) | `0.75` |
| `frames` | Number of frames in the looping GIF | `32` |
| `fps` | Animation framerate | `20` |
| `festive` | Enable holiday fairy lights (`true`, `false`, or empty for auto) | `""` |

> **Note:** Seasons are **100% automated** (`season: auto`). The tree dynamically transitions with real-world calendar months and cannot be manually overridden—giving you an authentic living bonsai that matures in real time.

---

## 🍂 Seasonal Gallery

| Spring | Summer |
| :---: | :---: |
| ![Spring](examples/sample_spring.gif) | ![Summer](examples/sample_summer.gif) |
| *Cherry blossoms & drifting petals* | *Lush canopy & cherries* |
| **Autumn** | **Winter** |
| ![Autumn](examples/sample_autumn.gif) | ![Winter](examples/sample_winter.gif) |
| *Crimson/golden leaf drifts* | *Snow drifts & festive lights* |

---

## 📜 License

Copyright (c) 2026 GitOmii404. All rights reserved.

Licensed under the **GNU General Public License v3.0 (GPL-3.0)**.  
Under this copyleft license, any modifications, distributions, or derivative works must retain the original copyright notice of GitOmii404, provide author attribution, and remain fully open-source under GPL-3.0. Claiming this work as proprietary or removing author attribution is strictly prohibited.
