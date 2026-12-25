# 🌸 Sakura Bonsai (`sakura-bonsai`)

> **A living, breathing GitHub activity bonsai tree for your profile README.**

<p align="center">
  <img src="examples/sample_spring.gif" width="480" alt="Sakura Bonsai Spring Animation" />
</p>

<p align="center">
  <a href="https://gitomii404.github.io/sakura-bonsai/"><img src="https://img.shields.io/badge/🌐%20Try%20Live%20Interactive%20Demo-ff69b4?style=for-the-badge" alt="Try Live Interactive Demo" /></a>
  <a href="docs/getting-started.md"><img src="https://img.shields.io/badge/📖%20Add%20to%20Your%20Profile-2ea44f?style=for-the-badge" alt="Add to Your Profile" /></a>
</p>

<p align="center">
  <a href="https://github.com/GitOmii404/sakura-bonsai/releases"><img src="https://img.shields.io/badge/GitHub%20Action-v1-ff69b4?style=flat-square&logo=githubactions" alt="GitHub Action" /></a>
  <a href="https://gitomii404.github.io/sakura-bonsai/"><img src="https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-brightgreen?style=flat-square&logo=githubpages" alt="Live Demo" /></a>
  <img src="https://img.shields.io/badge/Python-3.8%2B-blue?style=flat-square&logo=python" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/C%2B%2B-17-00599C?style=flat-square&logo=c%2B%2B" alt="C++17" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-green?style=flat-square" alt="GPL-3.0 License" /></a>
</p>

<p align="center">
  Ready in under a minute — follow the <a href="docs/getting-started.md">Getting Started Guide</a> or explore the <a href="https://gitomii404.github.io/sakura-bonsai/">Live Interactive Demo</a>.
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

---

## 📁 Repository Structure

```text
.
├── .github/            # CI tests, GitHub Pages, Releases, Dependabot & issue forms
├── cpp/                # Ultra-fast native C++17 renderer
├── demo/               # Interactive browser simulator (GitHub Pages source)
├── docs/               # Getting-started guide for Action, CLI & Python library
├── examples/           # Profile README workflow template & seasonal GIF showcase
├── src/sakura_bonsai/  # Python renderer, GitHub collector, models & CLI
├── tests/              # Unit & rendering test suite
└── action.yml          # GitHub Action entrypoint
```

---

## ⭐ Support, Feedback & Contributing

Feedback, ideas, and bug reports are always welcome and appreciated!

- 💬 **Share Feedback or Request a Feature:** [Open an Issue](https://github.com/GitOmii404/sakura-bonsai/issues/new/choose)
- 🌸 **Show Off Your Tree:** Share your GitHub profile link in Issues so others can see Sakura Bonsai in the wild
- 🤝 **Contribute:** Check [CONTRIBUTING.md](CONTRIBUTING.md) if you'd like to submit a pull request
- ⭐ **Support:** If Sakura Bonsai brings a calm seasonal touch to your profile, consider leaving a **Star**!

---

## 👤 Author

**Om Magar**
- Email: [ommagar414@gmail.com](mailto:ommagar414@gmail.com)
- GitHub: [@GitOmii404](https://github.com/GitOmii404)

---

Copyright (c) 2026 GitOmii404. All rights reserved.  
Licensed under the **GNU General Public License v3.0 (GPL-3.0)**.  
Under this copyleft license, any modifications, distributions, or derivative works must retain the original copyright notice of GitOmii404, provide author attribution, and remain fully open-source under GPL-3.0. Claiming this work as proprietary or removing author attribution is strictly prohibited.
