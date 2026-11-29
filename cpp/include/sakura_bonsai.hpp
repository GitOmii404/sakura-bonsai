#ifndef SAKURA_BONSAI_HPP
#define SAKURA_BONSAI_HPP

#include <string>
#include <vector>
#include <cmath>
#include <cstdint>
#include <algorithm>

namespace sakura {

enum class Season {
    Spring,
    Summer,
    Autumn,
    Winter
};

struct BonsaiState {
    std::string username = "bonsai-user";
    int contrib = 900;
    int streak = 45;
    int inactive = 0;
    Season season = Season::Spring;
    std::string theme = "Tokoname";
    bool festive = false;
    bool snow = true;
    int width = 540;   // Default C++ resolution for fast rendering
    int height = 385;
    int frames = 24;
    int fps = 20;

    void clamp() {
        if (contrib < 0) contrib = 0;
        if (streak < 0) streak = 0;
        if (streak > contrib) streak = contrib;
        if (inactive < 0) inactive = 0;
    }
};

class BonsaiRenderer {
public:
    explicit BonsaiRenderer(const BonsaiState& state);
    ~BonsaiRenderer() = default;

    // Render a single frame (RGBA format, size = width * height * 4)
    void render_frame(float t_norm, std::vector<uint8_t>& out_rgba);

    // Render animated GIF to file
    bool render_gif(const std::string& filepath);

private:
    BonsaiState state_;
    int w_;
    int h_;

    // Drawing primitives
    void draw_ellipse(std::vector<uint8_t>& buf, float cx, float cy, float rx, float ry,
                      uint8_t r, uint8_t g, uint8_t b, uint8_t a);
    void draw_line(std::vector<uint8_t>& buf, float x0, float y0, float x1, float y1, float thickness,
                   uint8_t r, uint8_t g, uint8_t b, uint8_t a);
    
    // Bonsai components
    void draw_contact_shadow(std::vector<uint8_t>& buf);
    void draw_pot(std::vector<uint8_t>& buf);
    void draw_soil(std::vector<uint8_t>& buf);
    void draw_moss_creep(std::vector<uint8_t>& buf);
    void draw_tree(std::vector<uint8_t>& buf, float sway);
    void draw_foliage(std::vector<uint8_t>& buf, float sway);
    void draw_particles(std::vector<uint8_t>& buf, float t_norm);
    void draw_festive_lights(std::vector<uint8_t>& buf, float t_norm, float sway);
};

} // namespace sakura

#endif // SAKURA_BONSAI_HPP
