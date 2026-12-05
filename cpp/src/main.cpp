#include "../include/sakura_bonsai.hpp"
#include <iostream>
#include <string>
#include <ctime>

static void print_usage(const char* prog) {
    std::cout << "Sakura Bonsai C++ Renderer\n"
              << "Usage: " << prog << " [options]\n"
              << "Options:\n"
              << "  --user <name>       GitHub username (default: bonsai-user)\n"
              << "  --contrib <n>       Total contributions (default: 900)\n"
              << "  --streak <n>        Commit streak in days (default: 45)\n"
              << "  --inactive <n>      Inactive days (default: 0)\n"
              << "  --festive           Enable festive fairy lights\n"
              << "  --output <path>     Output GIF file (default: bonsai.gif)\n"
              << "  --frames <n>        Number of frames (default: 24)\n"
              << "  --fps <n>           Frames per second (default: 20)\n"
              << "  --width <n>         Output width (default: 540)\n"
              << "  --height <n>        Output height (default: 385)\n";
}

int main(int argc, char* argv[]) {
    sakura::BonsaiState state;

    // Automatically resolve season based on real-world calendar month
    std::time_t now_time = std::time(nullptr);
    std::tm* local_time = std::localtime(&now_time);
    int current_month = local_time ? (local_time->tm_mon + 1) : 4;
    if (current_month >= 3 && current_month <= 5) state.season = sakura::Season::Spring;
    else if (current_month >= 6 && current_month <= 8) state.season = sakura::Season::Summer;
    else if (current_month >= 9 && current_month <= 11) state.season = sakura::Season::Autumn;
    else state.season = sakura::Season::Winter;

    std::string output_path = "bonsai.gif";

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--help" || arg == "-h") {
            print_usage(argv[0]);
            return 0;
        } else if (arg == "--user" && i + 1 < argc) {
            state.username = argv[++i];
        } else if (arg == "--contrib" && i + 1 < argc) {
            state.contrib = std::stoi(argv[++i]);
        } else if (arg == "--streak" && i + 1 < argc) {
            state.streak = std::stoi(argv[++i]);
        } else if (arg == "--inactive" && i + 1 < argc) {
            state.inactive = std::stoi(argv[++i]);
        } else if (arg == "--festive") {
            state.festive = true;
        } else if (arg == "--output" && i + 1 < argc) {
            output_path = argv[++i];
        } else if (arg == "--frames" && i + 1 < argc) {
            state.frames = std::stoi(argv[++i]);
        } else if (arg == "--fps" && i + 1 < argc) {
            state.fps = std::stoi(argv[++i]);
        } else if (arg == "--width" && i + 1 < argc) {
            state.width = std::stoi(argv[++i]);
        } else if (arg == "--height" && i + 1 < argc) {
            state.height = std::stoi(argv[++i]);
        }
    }

    std::cout << "Rendering Sakura Bonsai with C++...\n"
              << "  User: " << state.username << "\n"
              << "  Contrib: " << state.contrib << " | Streak: " << state.streak << "d\n"
              << "  Output: " << output_path << " (" << state.width << "x" << state.height << ", "
              << state.frames << " frames @ " << state.fps << "fps)\n";

    sakura::BonsaiRenderer renderer(state);
    if (renderer.render_gif(output_path)) {
        std::cout << "Successfully rendered: " << output_path << "\n";
        return 0;
    } else {
        std::cerr << "Failed to render GIF!\n";
        return 1;
    }
}
