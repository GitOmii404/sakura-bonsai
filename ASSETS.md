# 🎨 Asset & Licensing Architecture (`sakura-bonsai`)

> **Ensuring 100% open-source licensing integrity, copyright compliance, and artistic flexibility.**

---

## 🏛️ Architecture Overview

To eliminate any risk of copyright infringement or DMCA takedowns, **Sakura Bonsai decouples its core rendering engine from visual art assets** using a modular **Art Pack Architecture**.

The project supports three operating modes:

1. **`--pack default` (Built-in Default Pack)**:
   - High-fidelity botanical layers blended with dynamic procedural particle physics, ambient occlusion contact shadows, wabi-sabi creeping moss, and festive lights.
2. **`--pack code` / `--pack minimal` (100% Procedural / Zero External Assets)**:
   - Completely image-free. The entire Tokoname terracotta ceramic pot, arched *kumokura* cloud feet, and gnarled *moyogi*-style trunk are drawn mathematically on-the-fly via Pillow vector geometry and procedural shaders.
   - **Guaranteed zero external image dependencies and 100% DMCA-immune.**
3. **`--pack <path>` (Custom Community Packs)**:
   - Users and organizations can provide their own custom art folders containing custom ceramic pots, trees, or pixel-art sprites.

---

## 📦 How to Create a Custom Art Pack

A custom pack is simply a folder containing any subset of the following transparent PNG files:

| File Name | Description | Optional? | Fallback if Missing |
| :--- | :--- | :---: | :--- |
| `pot.png` | Ceramic bonsai pot container (1000×680, RGBA) | Yes | Procedural Tokoname pot |
| `pot_weathered.png` | Antique terracotta weathered finish with clay sheen | Yes | Falls back to `pot.png` or procedural pot |
| `tree.png` | Bonsai trunk and bough structure (1000×680, RGBA) | Yes | Procedural gnarled bonsai trunk |
| `fl.png` | Spring cherry blossom flower sprite | Yes | Procedural cherry blossom bloom |
| `lf.png` | Summer emerald / autumn leaf sprite | Yes | Procedural foliage ellipses |
| `snow.png` | Winter snow bough canopy mantle | Yes | Procedural snow drifts |
| `skeleton.json` | 3D coordinate hubs for branch foliage and fairy lights | Yes | Default embedded 1,222-point skeleton |

### Using a Custom Pack

#### In GitHub Actions (`.github/workflows/bonsai.yml`):
```yaml
- uses: GitOmii404/sakura-bonsai@v1
  with:
    user: ${{ github.repository_owner }}
    pack: ./my-art-pack   # Path to your private or custom pack folder
```

#### Via CLI:
```bash
python -m sakura_bonsai.cli render --user GitOmii404 --pack ./my-art-pack --output bonsai.gif
```

#### Running in Pure Procedural Mode (Zero Assets):
```bash
python -m sakura_bonsai.cli render --user GitOmii404 --pack code --output bonsai.gif
```

---

## 📜 Legal & Licensing Guidelines for Asset Packs

Any asset pack intended for public redistribution in this repository must comply with the following standards:

1. **Public Domain / CC0 1.0 Universal**:
   - Assets should be sourced from verified public domain collections such as:
     - **Smithsonian Open Access** (Edo-period botanical prints, Japanese Tokoname ceramics).
     - **Metropolitan Museum of Art (Open Access)** (antique Japanese bonsai containers, *ukiyo-e* sakura art).
     - **Biodiversity Heritage Library** (scientific botanical illustrations of *Prunus serrulata*).
2. **Original / Code-Drawn Art**:
   - Self-authored vector or digital artwork released under CC0 or GPL-3.0.
3. **Strict Prohibition**:
   - Stock photos with non-redistribution clauses, scraped web images, or unverified AI outputs with ambiguous terms of service are strictly prohibited from public distribution.
