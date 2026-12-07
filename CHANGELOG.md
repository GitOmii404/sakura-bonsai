# Changelog

All notable changes to **Sakura Bonsai** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-07

### Added
- **Activity-Driven Botanical Engine**: Growth stages (`Seedling` < 50, `Sapling` < 300, `Bonsai` ≥ 300 contributions), commit-streak creeping moss tiers (`15+`, `45+`, `80+` days), and inactivity wilting/drought cues.
- **Real-World 12-Month Calendar Sync (`season: auto`)**:
  - **Spring (Mar–May)**: Blooming sakura canopy, drifting petals, seasonal ground petal piles, and 2 high-contrast butterflies in the upper crown.
  - **Summer (Jun–Aug)**: Emerald foliage, morning dew, *Tsuyu* rainfall, breeze leaves, and a growing *Yamagara* bird family (nest → chicks → 6 flying/hopping birds).
  - **Autumn (Sep–Nov)**: Crimson, amber, and gold canopy transitions with swirling wind gusts and fallen leaf piles.
  - **Winter (Dec–Feb)**: Snow-blanketed branches, crystalline snowfall, snowbanks, and Santa + Elves stacking gifts around and atop the Tokoname pot.
  - **Holiday Window (Dec 1 – Jan 6)**: Automatic fairy lights on branches with real-time colored specular reflections along the ceramic rim.
- **Dual Rendering Engines**: Pure Python (`Pillow` + `numpy`) renderer/CLI and native **C++17** executable (`cpp/`).
- **Pluggable Art Packs**: Supports `default`, pure procedural `code`, `minimal`, and custom pack directories via `--pack`.
- **Interactive Web Simulator**: Browser simulator in `demo/index.html` with GitHub Pages deployment workflow.
- **GitHub Action (`action.yml`) & Showcase GIFs**: Default `64` frames @ `10` fps (`6.4s` spring/summer/autumn loops, `12.8s` winter delivery loop) matching the live browser simulator speed.
- **Community & Release Infrastructure**: `docs/getting-started.md`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, Dependabot, GitHub Pages, and tag-based release workflow.
