#include "../include/sakura_bonsai.hpp"
#include "../include/gif.h"
#include <iostream>
#include <cmath>

namespace sakura {

static const float PI = 3.14159265358979323846f;
static const float TAU = 2.0f * PI;

static inline float pseudo_random(float seed) {
    float n = std::sin(seed * 12.9898f) * 43758.5453f;
    return n - std::floor(n);
}

static inline void blend_pixel(uint8_t* dst, uint8_t r, uint8_t g, uint8_t b, uint8_t a) {
    if (a == 0) return;
    float sa = a / 255.0f;
    float da = dst[3] / 255.0f;
    float out_a = sa + da * (1.0f - sa);
    if (out_a > 0.001f) {
        dst[0] = static_cast<uint8_t>((r * sa + dst[0] * da * (1.0f - sa)) / out_a);
        dst[1] = static_cast<uint8_t>((g * sa + dst[1] * da * (1.0f - sa)) / out_a);
        dst[2] = static_cast<uint8_t>((b * sa + dst[2] * da * (1.0f - sa)) / out_a);
        dst[3] = static_cast<uint8_t>(out_a * 255.0f);
    }
}

BonsaiRenderer::BonsaiRenderer(const BonsaiState& state)
    : state_(state), w_(state.width), h_(state.height) {
    state_.clamp();
}

void BonsaiRenderer::draw_ellipse(std::vector<uint8_t>& buf, float cx, float cy, float rx, float ry,
                                  uint8_t r, uint8_t g, uint8_t b, uint8_t a) {
    int x0 = std::max(0, static_cast<int>(cx - rx - 1));
    int x1 = std::min(w_ - 1, static_cast<int>(cx + rx + 1));
    int y0 = std::max(0, static_cast<int>(cy - ry - 1));
    int y1 = std::min(h_ - 1, static_cast<int>(cy + ry + 1));

    float rx2 = rx * rx;
    float ry2 = ry * ry;

    for (int y = y0; y <= y1; ++y) {
        float dy = y - cy;
        float dy2 = dy * dy;
        for (int x = x0; x <= x1; ++x) {
            float dx = x - cx;
            float val = (dx * dx) / rx2 + dy2 / ry2;
            if (val <= 1.0f) {
                float edge = 1.0f - val;
                uint8_t alpha = a;
                if (edge < 0.2f) {
                    alpha = static_cast<uint8_t>(a * (edge / 0.2f));
                }
                int idx = (y * w_ + x) * 4;
                blend_pixel(&buf[idx], r, g, b, alpha);
            }
        }
    }
}

void BonsaiRenderer::draw_contact_shadow(std::vector<uint8_t>& buf) {
    float sx = w_ / 1080.0f;
    float sy = h_ / 770.0f;

    // Belly occlusion shadow
    draw_ellipse(buf, 545.0f * sx, 712.0f * sy, 180.0f * sx, 9.5f * sy, 14, 16, 20, 55);
    // Left foot contact
    draw_ellipse(buf, 428.0f * sx, 711.0f * sy, 44.0f * sx, 5.5f * sy, 10, 12, 16, 120);
    // Right foot contact
    draw_ellipse(buf, 662.0f * sx, 711.0f * sy, 42.0f * sx, 5.5f * sy, 10, 12, 16, 120);
}

void BonsaiRenderer::draw_pot(std::vector<uint8_t>& buf) {
    float sx = w_ / 1080.0f;
    float sy = h_ / 770.0f;

    // Terracotta Tokoname pot body
    float pot_cx = 545.0f * sx;
    float pot_cy = 660.0f * sy;
    float pot_rx = 190.0f * sx;
    float pot_ry = 45.0f * sy;

    // Main pot belly
    draw_ellipse(buf, pot_cx, pot_cy, pot_rx, pot_ry, 148, 76, 52, 255);
    // Upper rim lip
    draw_ellipse(buf, pot_cx, 606.0f * sy, 192.0f * sx, 16.5f * sy, 122, 60, 40, 255);
    // Rim bevel highlight
    draw_ellipse(buf, pot_cx, 608.0f * sy, 188.0f * sx, 14.0f * sy, 168, 92, 65, 255);
    // Sculpted left foot
    draw_ellipse(buf, 428.0f * sx, 706.0f * sy, 38.0f * sx, 8.0f * sy, 115, 54, 35, 255);
    // Sculpted right foot
    draw_ellipse(buf, 662.0f * sx, 706.0f * sy, 36.0f * sx, 8.0f * sy, 115, 54, 35, 255);
}

void BonsaiRenderer::draw_soil(std::vector<uint8_t>& buf) {
    float sx = w_ / 1080.0f;
    float sy = h_ / 770.0f;
    float mx0 = 545.0f * sx;
    float my0 = 606.0f * sy;
    float rx = 186.0f * sx;
    float ry = 15.0f * sy;

    if (state_.season == Season::Spring) {
        draw_ellipse(buf, mx0, my0, rx, ry, 38, 86, 42, 240);
    } else if (state_.season == Season::Summer) {
        if (state_.inactive < 3)
            draw_ellipse(buf, mx0, my0, rx, ry, 45, 95, 48, 240);
        else if (state_.inactive < 8)
            draw_ellipse(buf, mx0, my0, rx, ry, 135, 120, 58, 240);
        else
            draw_ellipse(buf, mx0, my0, rx, ry, 175, 140, 75, 240);
    } else if (state_.season == Season::Autumn) {
        draw_ellipse(buf, mx0, my0, rx, ry, 105, 82, 45, 240);
    } else {
        // Winter snow cover
        draw_ellipse(buf, mx0, my0, rx, ry, 240, 245, 255, 250);
        draw_ellipse(buf, mx0, my0 - 2.0f * sy, rx * 0.85f, ry * 0.7f, 255, 255, 255, 255);
    }
}

void BonsaiRenderer::draw_moss_creep(std::vector<uint8_t>& buf) {
    if (state_.streak < 15) return;
    float sx = w_ / 1080.0f;
    float sy = h_ / 770.0f;

    float amt = std::min(1.0f, (state_.streak - 15.0f) / 70.0f);
    float mx0 = 545.0f * sx;
    float my0 = 606.0f * sy;
    float rx = 188.0f * sx;
    float ry = 15.5f * sy;

    int num_colonies = 4;
    float colony_angles[4] = {0.28f * PI, 0.44f * PI, 0.62f * PI, 0.78f * PI};
    float colony_creeps[4] = {0.035f, 0.025f, 0.040f, 0.030f};

    uint8_t mr = 42, mg = 98, mb = 54;
    if (state_.inactive >= 3 && state_.inactive < 8) {
        mr = 68; mg = 88; mb = 45;
    } else if (state_.inactive >= 8) {
        mr = 125; mg = 105; mb = 62;
    }

    for (int c = 0; c < num_colonies; ++c) {
        float ang_c = colony_angles[c];
        int n_pts = static_cast<int>(25 * (0.4f + 0.6f * amt));
        for (int p = 0; p < n_pts; ++p) {
            float seed = c * 100.0f + p;
            float off = (pseudo_random(seed * 3.1f) - 0.5f) * 0.16f;
            float ang = ang_c + off;
            float prot = (1.0f - std::abs(off) / 0.16f) * colony_creeps[c] * amt;
            float rad_scale = 0.990f + pseudo_random(seed * 7.3f) * (0.015f + prot);

            float tx = mx0 + std::cos(ang) * rx * rad_scale;
            float ty = my0 + std::sin(ang) * ry * rad_scale;
            float tw = (1.8f + pseudo_random(seed * 9.1f) * 2.2f) * sx;
            float th = (1.0f + pseudo_random(seed * 11.3f) * 1.4f) * sy;

            draw_ellipse(buf, tx, ty, tw, th, mr, mg, mb, 180);
        }
    }
}

void BonsaiRenderer::draw_tree(std::vector<uint8_t>& buf, float sway) {
    float sx = w_ / 1080.0f;
    float sy = h_ / 770.0f;

    float root_x = 545.0f * sx;
    float root_y = 610.0f * sy;

    // Procedural majestic trunk and primary boughs
    float sway_top = sway * 45.0f * sx;
    float trunk_top_x = 525.0f * sx + sway_top;
    float trunk_top_y = 320.0f * sy;

    // Trunk layers
    for (int step = 0; step < 40; ++step) {
        float t = step / 40.0f;
        float cx = root_x + (trunk_top_x - root_x) * t - std::sin(t * PI) * 25.0f * sx;
        float cy = root_y + (trunk_top_y - root_y) * t;
        float rad = (24.0f * (1.0f - t * 0.65f)) * sx;
        draw_ellipse(buf, cx, cy, rad, rad * 0.85f, 62, 42, 28, 255);
        draw_ellipse(buf, cx - rad * 0.2f, cy, rad * 0.7f, rad * 0.6f, 85, 58, 38, 255);
    }
}

void BonsaiRenderer::draw_foliage(std::vector<uint8_t>& buf, float sway) {
    float sx = w_ / 1080.0f;
    float sy = h_ / 770.0f;

    int n_clusters = std::min(45, static_cast<int>(12 + (state_.contrib / 1500.0f) * 33));
    for (int i = 0; i < n_clusters; ++i) {
        float seed = i * 13.7f;
        float ang = pseudo_random(seed) * TAU;
        float dist = (45.0f + pseudo_random(seed * 1.5f) * 140.0f) * sx;
        float bx = 525.0f * sx + std::cos(ang) * dist + sway * 30.0f * sx;
        float by = 310.0f * sy + std::sin(ang) * dist * 0.55f;
        float fr = (12.0f + pseudo_random(seed * 2.3f) * 8.0f) * sx;

        if (state_.season == Season::Spring) {
            // Sakura pink blossoms
            draw_ellipse(buf, bx, by, fr, fr * 0.85f, 255, 195, 210, 220);
            draw_ellipse(buf, bx, by, fr * 0.5f, fr * 0.45f, 255, 235, 242, 245);
        } else if (state_.season == Season::Summer) {
            // Emerald foliage
            draw_ellipse(buf, bx, by, fr * 1.1f, fr * 0.9f, 42, 118, 55, 225);
            draw_ellipse(buf, bx - 2.0f * sx, by - 2.0f * sy, fr * 0.6f, fr * 0.5f, 68, 155, 76, 235);
        } else if (state_.season == Season::Autumn) {
            // Blazing autumn
            uint8_t ar = (i % 2 == 0) ? 218 : 235;
            uint8_t ag = (i % 2 == 0) ? 65 : 120;
            draw_ellipse(buf, bx, by, fr * 1.05f, fr * 0.85f, ar, ag, 18, 230);
        } else if (state_.season == Season::Winter && state_.snow) {
            // Snow piles
            draw_ellipse(buf, bx, by - 4.0f * sy, fr * 0.85f, fr * 0.45f, 245, 248, 255, 240);
        }
    }
}

void BonsaiRenderer::draw_particles(std::vector<uint8_t>& buf, float t_norm) {
    float sx = w_ / 1080.0f;
    float sy = h_ / 770.0f;

    int n_parts = 24;
    for (int i = 0; i < n_parts; ++i) {
        float phase = std::fmod(t_norm + i / static_cast<float>(n_parts), 1.0f);
        float x_start = (220.0f + pseudo_random(i * 17.3f) * 640.0f) * sx;
        float px = x_start + std::sin(phase * TAU * 1.5f + i) * 35.0f * sx + phase * 60.0f * sx;
        float py = (80.0f + phase * 620.0f) * sy;

        if (state_.season == Season::Spring) {
            draw_ellipse(buf, px, py, 4.5f * sx, 2.8f * sy, 255, 205, 218, 215);
        } else if (state_.season == Season::Autumn) {
            draw_ellipse(buf, px, py, 5.0f * sx, 3.2f * sy, 225, 110, 20, 215);
        } else if (state_.season == Season::Winter && state_.snow) {
            draw_ellipse(buf, px, py, 2.0f * sx, 2.0f * sy, 248, 252, 255, 220);
        }
    }
}

void BonsaiRenderer::draw_festive_lights(std::vector<uint8_t>& buf, float t_norm, float sway) {
    float sx = w_ / 1080.0f;
    float sy = h_ / 770.0f;

    float now = t_norm * TAU;
    for (int i = 0; i < 35; ++i) {
        float seed = i * 9.3f;
        float ang = pseudo_random(seed) * TAU;
        float dist = (50.0f + pseudo_random(seed * 1.8f) * 130.0f) * sx;
        float lx = 525.0f * sx + std::cos(ang) * dist + sway * 25.0f * sx;
        float ly = 320.0f * sy + std::sin(ang) * dist * 0.5f;

        float b = 0.7f + 0.3f * std::sin(now * (1.0f + (i % 5) * 0.2f) + i);
        uint8_t lr = (i % 3 == 0) ? 255 : ((i % 3 == 1) ? 45 : 255);
        uint8_t lg = (i % 3 == 0) ? 210 : ((i % 3 == 1) ? 215 : 45);
        uint8_t lb = (i % 3 == 0) ? 55 : ((i % 3 == 1) ? 255 : 50);

        draw_ellipse(buf, lx, ly, 6.0f * b * sx, 6.0f * b * sy, lr, lg, lb, static_cast<uint8_t>(110 * b));
        draw_ellipse(buf, lx, ly, 2.2f * sx, 2.2f * sy, 255, 255, 255, static_cast<uint8_t>(245 * b));

        // Rim reflection
        float dx_rim = (lx - 545.0f * sx) / (185.0f * sx);
        if (ly > 350.0f * sy && std::abs(dx_rim) < 0.95f) {
            float y_rim = (606.0f + std::sqrt(std::max(0.0f, 1.0f - dx_rim * dx_rim)) * 15.2f) * sy;
            draw_ellipse(buf, lx, y_rim, 8.0f * b * sx, 2.2f * b * sy, lr, lg, lb, static_cast<uint8_t>(75 * b));
        }
    }
}

void BonsaiRenderer::render_frame(float t_norm, std::vector<uint8_t>& out_rgba) {
    out_rgba.assign(w_ * h_ * 4, 0);

    float sway = std::sin(t_norm * TAU) * 0.016f;

    // Render layers in physical depth order
    draw_contact_shadow(out_rgba);
    draw_pot(out_rgba);
    draw_soil(out_rgba);
    draw_moss_creep(out_rgba);
    draw_tree(out_rgba, sway);
    draw_foliage(out_rgba, sway);
    draw_particles(out_rgba, t_norm);

    if (state_.festive) {
        draw_festive_lights(out_rgba, t_norm, sway);
    }
}

bool BonsaiRenderer::render_gif(const std::string& filepath) {
    GifWriter writer;
    uint32_t delay = static_cast<uint32_t>(100 / state_.fps);

    if (!GifBegin(&writer, filepath.c_str(), w_, h_, delay, 8, false)) {
        return false;
    }

    std::vector<uint8_t> frame_buf(w_ * h_ * 4);
    for (int i = 0; i < state_.frames; ++i) {
        float t_norm = i / static_cast<float>(state_.frames);
        render_frame(t_norm, frame_buf);
        GifWriteFrame(&writer, frame_buf.data(), w_, h_, delay, 8, false);
    }

    return GifEnd(&writer);
}

} // namespace sakura
