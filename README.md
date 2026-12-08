# 🌸 Sakura Bonsai (`sakura-bonsai`)

> **A living, breathing GitHub activity bonsai tree for your profile README.**

<p align="center">
  <img src="examples/sample_spring.gif" width="480" alt="Sakura Bonsai Spring Animation" />
</p>

<p align="center">
  <a href="https://gitomii404.github.io/sakura-bonsai/"><img src="https://img.shields.io/badge/🌐%20Try%20Live%20Interactive%20Demo-ff69b4?style=for-the-badge" alt="Try Live Interactive Demo" /></a>
</p>

<p align="center">
  <a href="https://github.com/GitOmii404/sakura-bonsai/releases"><img src="https://img.shields.io/badge/GitHub%20Action-v1-ff69b4?style=flat-square&logo=githubactions" alt="GitHub Action" /></a>
  <a href="https://gitomii404.github.io/sakura-bonsai/"><img src="https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-brightgreen?style=flat-square&logo=githubpages" alt="Live Demo" /></a>
  <img src="https://img.shields.io/badge/Python-3.8%2B-blue?style=flat-square&logo=python" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/C%2B%2B-17-00599C?style=flat-square&logo=c%2B%2B" alt="C++17" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-green?style=flat-square" alt="GPL-3.0 License" /></a>
</p>

---

## ✨ Features

- 🌿 **Activity-Driven Botanical Growth**: Branches, trunk girth, and roots mature with your total GitHub contributions (`Seedling` < 50, `Sapling` < 300, `Bonsai` ≥ 300).
- 🌸 **Four Dynamic Seasons (Strictly Real-World Calendar Sync)**:
  - Synchronizes automatically with real-world calendar months (`season: auto` cannot be overridden — your bonsai tree naturally matures through the year in real time).
  - **Spring (Mar–May)**: Soft cherry blossoms flutter on boughs while pink petals drift, settle on the ground, and 2 high-contrast butterflies visit the upper crown.
  - **Summer (Jun–Aug)**: Lush emerald canopy with morning dew, soft summer rain, drifting breeze leaves, and a growing *Yamagara* songbird family (nest building → chicks → 6 birds flying & hopping across branches).
  - **Autumn (Sep–Nov)**: Fiery crimson, blazing orange, and golden foliage carpet the pot.
  - **Winter (Dec–Feb)**: Pillowy snow mounds blanket the branches with crystalline snowflakes, snowbanks, plus Santa & Elves stacking gifts around & on the pot (while a sneaky **Grinch** tries to steal `1–2` — or *all* if your repo sits inactive!).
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
- 🌐 **Interactive Demo**: Play with contributions, commit streak, inactivity, and all 12 months live in your browser: **[gitomii404.github.io/sakura-bonsai](https://gitomii404.github.io/sakura-bonsai/)** ([`demo/index.html`](demo/index.html)).

---

## 🚀 Quick Start (Profile README)

> Full guide for the **GitHub Action**, **CLI**, and **Python Library**: see [docs/getting-started.md](docs/getting-started.md).

### 1. Add the Daily Workflow
In your `<username>/<username>` profile repository:
1. Enable **Settings → Actions → General → Workflow permissions → Read and write permissions**.
2. *(Optional, if most of your commits are in private repos)* Enable **GitHub Profile Settings → Contributions & Activity → Include private contributions on my profile** so `GITHUB_TOKEN` counts them.
3. Add `.github/workflows/bonsai.yml` (ready-to-copy template in [examples/bonsai.yml](examples/bonsai.yml)):

```yaml
name: Sakura Bonsai Daily Update

on:
  schedule:
    - cron: "30 0 * * *"
  workflow_dispatch:

permissions:
  contents: write

concurrency: bonsai

jobs:
  bonsai:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Generate Sakura Bonsai
        uses: GitOmii404/sakura-bonsai@v1
        with:
          user: ${{ github.repository_owner }}
          github_token: ${{ secrets.GITHUB_TOKEN }}
          output_dir: bonsai
          theme: Tokoname
          bg: transparent
          scale: 0.75
          frames: 64
          fps: 10

      - name: Commit and push the updated bonsai
        shell: bash
        run: |
          git add bonsai/bonsai.gif
          git diff --cached --quiet && exit 0
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git commit -m "bonsai: nurture the daily bonsai"
          git push
```

### 2. Embed in Your Profile `README.md`

```markdown
<p align="center">
  <img src="./bonsai/bonsai.gif" alt="My Sakura Bonsai" width="480" />
</p>
```

### ⚙️ Action Inputs

| Input | Default | Description |
| :--- | :--- | :--- |
| `user` | `github.repository_owner` | GitHub username to fetch stats for |
| `github_token` | `github.token` | GitHub token (`GITHUB_TOKEN` or PAT) |
| `output_dir` | `bonsai` | Output directory for `bonsai.gif` |
| `theme` | `Tokoname` | Pot theme (`Tokoname`, `Natural`, `Dark`, `Python`, `JavaScript`, `Rust`, `Go`, `Java`) |
| `pack` | `default` | Art pack (`default`, `code`, `minimal`, or custom directory) |
| `bg` | `transparent` | Background (`transparent`, `dark`, `light`) |
| `scale` | `0.75` | Scale factor (`0.5` – `1.0`) |
| `frames` | `64` | Animation frame count (`64` frames @ `10` fps = `6.4s` loop) |
| `fps` | `10` | Animation framerate (frames per second) |
| `festive` | `""` | Override holiday lights (`true`, `false`, or auto Dec 1 – Jan 6) |

---

## 💻 CLI & Python Library

```bash
# Install directly from GitHub
pip install git+https://github.com/GitOmii404/sakura-bonsai.git

# Or clone and install locally
pip install .

# Render from your GitHub profile
sakura-bonsai render --user GitOmii404 --output bonsai.gif

# Render with custom stats
sakura-bonsai render --user demo --contrib 900 --streak 45 --output bonsai.gif
```

```python
from sakura_bonsai import BonsaiState, render_bonsai_gif

state = BonsaiState(username="GitOmii404", contrib=900, streak=45, theme="Tokoname", scale=0.75)
render_bonsai_gif(state, "bonsai.gif")
```

Prebuilt native **C++17** CLI binaries are available on the [Releases](https://github.com/GitOmii404/sakura-bonsai/releases) page.

---

## 🍂 Seasonal Simulation & Gallery

Sakura Bonsai **automatically simulates real-world seasons** in sync with the calendar year (`season: auto`). Every day your profile workflow runs, the tree transitions naturally through all four seasons:

<div align="center">
<table>
  <tr>
    <th align="center">🌸 Spring (Mar – May)</th>
    <th align="center">🌿 Summer (Jun – Aug)</th>
  </tr>
  <tr>
    <td align="center">
      <img src="examples/sample_spring.gif" width="350" alt="Sakura Bonsai Spring Simulation" /><br />
      <em>Cherry blossoms, drifting petals &amp; pollinator butterflies</em>
    </td>
    <td align="center">
      <img src="examples/sample_summer.gif" width="350" alt="Sakura Bonsai Summer Simulation" /><br />
      <em>Emerald canopy, woven nest &amp; Yamagara family</em>
    </td>
  </tr>
  <tr>
    <th align="center">🍁 Autumn (Sep – Nov)</th>
    <th align="center">❄️ Winter (Dec – Feb)</th>
  </tr>
  <tr>
    <td align="center">
      <img src="examples/sample_autumn.gif" width="350" alt="Sakura Bonsai Autumn Simulation" /><br />
      <em>Crimson, amber &amp; golden leaf gusts</em>
    </td>
    <td align="center">
      <img src="examples/sample_winter.gif" width="350" alt="Sakura Bonsai Winter Simulation" /><br />
      <em>Snow mantle, snowfall, fairy lights &amp; Santa's gifts</em>
    </td>
  </tr>
</table>
</div>

### 📅 12-Month Calendar Cycle

| Months | Active Season | Simulated Atmosphere |
| :--- | :--- | :--- |
| **March – May** | 🌸 **Spring** | Soft pink sakura blossoms cover the boughs while petals drift and 2 high-contrast butterflies visit the upper crown. |
| **June – August** | 🌿 **Summer** | Dense emerald foliage with morning dew, *Tsuyu* rain, and a growing *Yamagara* bird family (nest → chicks → 6 birds flying & playing). |
| **September – November** | 🍁 **Autumn** | Canopy shifts to crimson, burnt orange, and gold with falling leaves carpeting the soil. |
| **December – February** | ❄️ **Winter** | Snow settles over the branches and pot soil as crystalline snowflakes drift downward while Santa & Elves stack gifts (and the Grinch sneaks in!). |
| **Dec 1 – Jan 6** | 🕯️ **Holiday Window** | Twinkling multi-colored fairy lights automatically illuminate the branches with rim reflections. |

> Note: The GitHub Action & CLI renderers follow the meteorological seasons above (`Mar–May`, `Jun–Aug`, `Sep–Nov`, `Dec–Feb`), while the [Interactive Browser Demo](https://gitomii404.github.io/sakura-bonsai/) lets you preview all 12 individual months (`Jan–Dec`) seamlessly.

### 🎮 Run the Simulation Locally

```bash
# 1. Generate all 4 seasonal animated GIFs in examples/
python -m sakura_bonsai.cli demo --dir examples

# 2. Launch the interactive browser simulator (contributions, streak, inactivity & seasons)
python -m http.server 3000 --directory demo
```

Open **`http://localhost:3000/`** in your browser to scrub through months, contributions, commit streaks, and inactivity in real time.

---

## 📁 Repository Structure

```text
.
├── .github/          # CI tests, GitHub Pages, Releases, Dependabot & issue forms
├── cpp/              # Ultra-fast native C++17 renderer
├── demo/             # Interactive browser simulator (GitHub Pages source)
├── docs/             # Getting-started guide for Action, CLI & Python library
├── examples/         # Profile README workflow template & seasonal GIF showcase
├── src/sakura_bonsai/# Python renderer, GitHub collector, models & CLI
├── tests/            # Unit & rendering test suite
└── action.yml        # GitHub Action entrypoint
```

---

## ⭐ Support & Contributing

If Sakura Bonsai brings a calm seasonal touch to your GitHub profile, consider giving the repo a **⭐ Star** or sharing your profile in Issues/Discussions!

- **Live Demo**: [gitomii404.github.io/sakura-bonsai](https://gitomii404.github.io/sakura-bonsai/)
- **Getting Started**: [docs/getting-started.md](docs/getting-started.md)
- **Changelog**: [CHANGELOG.md](CHANGELOG.md)
- **Contributing**: [CONTRIBUTING.md](CONTRIBUTING.md)
- **Code of Conduct**: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- **Security Policy**: [SECURITY.md](SECURITY.md)

Copyright (c) 2026 GitOmii404. All rights reserved.  
Licensed under the **GNU General Public License v3.0 (GPL-3.0)**.  
Under this copyleft license, any modifications, distributions, or derivative works must retain the original copyright notice of GitOmii404, provide author attribution, and remain fully open-source under GPL-3.0. Claiming this work as proprietary or removing author attribution is strictly prohibited.
