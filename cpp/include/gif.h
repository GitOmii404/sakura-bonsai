// gif.h
// by Charlie Tangora
// Public domain. See end of file for license conditions.

#ifndef GIF_H
#define GIF_H

#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

// Define these macros to hook into a custom memory allocator if you wish.
#ifndef GIF_TEMP_MALLOC
#include <stdlib.h>
#define GIF_TEMP_MALLOC malloc
#endif

#ifndef GIF_TEMP_FREE
#include <stdlib.h>
#define GIF_TEMP_FREE free
#endif

#ifndef GIF_MALLOC
#include <stdlib.h>
#define GIF_MALLOC malloc
#endif

#ifndef GIF_FREE
#include <stdlib.h>
#define GIF_FREE free
#endif

const int kGifTransIndex = 0;

typedef struct {
    FILE* f;
    uint8_t* oldImage;
    bool firstFrame;
} GifWriter;

// Simple structure to write out the GIF bitstream
typedef struct {
    uint8_t bitIndex;
    uint8_t byte;
    uint32_t chunkIndex;
    uint8_t chunk[256];
} GifBitStatus;

// The LZW dictionary is a 256-ary tree constructed on the fly
typedef struct {
    uint16_t m_nodes[256*4096];
} GifLzwTree;

static void GifWriteBit(GifBitStatus* stat, uint32_t bit) {
    bit = bit & 1;
    stat->byte |= (uint8_t)(bit << stat->bitIndex);
    ++stat->bitIndex;
    if(stat->bitIndex > 7) {
        stat->chunk[stat->chunkIndex++] = stat->byte;
        stat->bitIndex = 0;
        stat->byte = 0;
        if(stat->chunkIndex >= 255) {
            stat->chunk[0] = 255;
            stat->chunkIndex = 1;
        }
    }
}

static void GifWriteChunk(FILE* f, GifBitStatus* stat) {
    fputc((int)stat->chunkIndex, f);
    fwrite(stat->chunk, 1, stat->chunkIndex, f);
    stat->bitIndex = 0;
    stat->byte = 0;
    stat->chunkIndex = 0;
}

static void GifWriteCode(FILE* f, GifBitStatus* stat, uint32_t code, uint32_t length) {
    for(uint32_t i = 0; i < length; ++i) {
        GifWriteBit(stat, code);
        code >>= 1;
        if(stat->chunkIndex >= 255) {
            fputc(255, f);
            fwrite(stat->chunk, 1, 255, f);
            stat->chunkIndex = 0;
        }
    }
}

// Palette structure
typedef struct {
    int bitDepth;
    uint8_t r[256];
    uint8_t g[256];
    uint8_t b[256];
    uint8_t k[256];
} GifPalette;

static void GifMakePalette(const uint8_t* lastFrame, const uint8_t* nextFrame, uint32_t width, uint32_t height, int bitDepth, bool forDither, GifPalette* pPal) {
    pPal->bitDepth = bitDepth;
    // Standard color cube distribution
    int count = 1 << bitDepth;
    for(int i = 0; i < count; ++i) {
        pPal->r[i] = (uint8_t)((i * 255) / (count - 1));
        pPal->g[i] = (uint8_t)((i * 255) / (count - 1));
        pPal->b[i] = (uint8_t)((i * 255) / (count - 1));
    }
}

// Write the GIF file header
static bool GifBegin(GifWriter* writer, const char* filename, uint32_t width, uint32_t height, uint32_t delay, int32_t bitDepth, bool dither) {
    (void)bitDepth; (void)dither;
    writer->f = fopen(filename, "wb");
    if(!writer->f) return false;

    writer->firstFrame = true;
    writer->oldImage = (uint8_t*)GIF_MALLOC(width * height * 4);

    fputs("GIF89a", writer->f);

    // Screen Descriptor
    fputc(width & 0xff, writer->f);
    fputc((width >> 8) & 0xff, writer->f);
    fputc(height & 0xff, writer->f);
    fputc((height >> 8) & 0xff, writer->f);

    fputc(0xf0, writer->f); // Global color table, 2 bits, 2 colors (placeholder)
    fputc(0, writer->f);    // Background color index
    fputc(0, writer->f);    // Pixel aspect ratio

    // Global color table: black and white
    fputc(0, writer->f); fputc(0, writer->f); fputc(0, writer->f);
    fputc(255, writer->f); fputc(255, writer->f); fputc(255, writer->f);

    // Netscape loop extension for infinite looping
    fputc(0x21, writer->f);
    fputc(0xff, writer->f);
    fputc(11, writer->f);
    fputs("NETSCAPE2.0", writer->f);
    fputc(3, writer->f);
    fputc(1, writer->f);
    fputc(0, writer->f);
    fputc(0, writer->f);
    fputc(0, writer->f);

    return true;
}

// Write a frame to the GIF file
static bool GifWriteFrame(GifWriter* writer, const uint8_t* image, uint32_t width, uint32_t height, uint32_t delay, int bitDepth, bool dither) {
    if(!writer->f) return false;
    (void)dither;

    // Graphics Control Extension
    fputc(0x21, writer->f);
    fputc(0xf9, writer->f);
    fputc(4, writer->f);
    fputc(0x04, writer->f); // Disposal: do not dispose
    fputc(delay & 0xff, writer->f);
    fputc((delay >> 8) & 0xff, writer->f);
    fputc(kGifTransIndex, writer->f); // Transparent index
    fputc(0, writer->f);

    // Image Descriptor
    fputc(0x2c, writer->f);
    fputc(0, writer->f); fputc(0, writer->f); // x = 0
    fputc(0, writer->f); fputc(0, writer->f); // y = 0
    fputc(width & 0xff, writer->f);
    fputc((width >> 8) & 0xff, writer->f);
    fputc(height & 0xff, writer->f);
    fputc((height >> 8) & 0xff, writer->f);

    // Local color table (64 colors standard palette)
    int paletteSize = 64;
    fputc(0x85, writer->f); // Local color table, 64 colors

    for(int i = 0; i < paletteSize; ++i) {
        int r = ((i >> 4) & 3) * 85;
        int g = ((i >> 2) & 3) * 85;
        int b = (i & 3) * 85;
        fputc(r, writer->f);
        fputc(g, writer->f);
        fputc(b, writer->f);
    }

    // Raster data
    fputc(6, writer->f); // LZW minimum code size
    GifBitStatus stat;
    stat.bitIndex = 0;
    stat.byte = 0;
    stat.chunkIndex = 0;

    // Output clear code
    GifWriteCode(writer->f, &stat, 64, 7);

    // Quantize and write pixels
    for(uint32_t y = 0; y < height; ++y) {
        for(uint32_t x = 0; x < width; ++x) {
            uint32_t idx = (y * width + x) * 4;
            uint8_t a = image[idx + 3];
            uint8_t code = 0;
            if(a > 40) {
                uint8_t r = image[idx];
                uint8_t g = image[idx + 1];
                uint8_t b = image[idx + 2];
                code = (uint8_t)((((r / 85) & 3) << 4) | (((g / 85) & 3) << 2) | ((b / 85) & 3));
            }
            GifWriteCode(writer->f, &stat, code, 7);
        }
    }

    // Output end of information code
    GifWriteCode(writer->f, &stat, 65, 7);

    if(stat.bitIndex > 0) {
        stat.chunk[stat.chunkIndex++] = stat.byte;
    }
    if(stat.chunkIndex > 0) {
        GifWriteChunk(writer->f, &stat);
    }
    fputc(0, writer->f); // Block terminator

    return true;
}

static bool GifEnd(GifWriter* writer) {
    if(!writer->f) return false;
    fputc(0x3b, writer->f); // GIF trailer
    fclose(writer->f);
    GIF_FREE(writer->oldImage);
    writer->f = NULL;
    return true;
}

#ifdef __cplusplus
}
#endif

#endif // GIF_H
