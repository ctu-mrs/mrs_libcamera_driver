#pragma once
#include <cstddef>
#include <cstdint>
#if defined(__ARM_NEON)
#include <arm_neon.h>
#endif

// Copy the high bytes of 16 bit pixels to a tightly packed 8 bit image.
// "stride" is the length of an input row in bytes.
inline void
narrow_to_8bit(const uint8_t *src, uint8_t *dst, const size_t width, const size_t height, const size_t stride)
{
  for (size_t y = 0; y < height; y++, src += stride, dst += width) {
    size_t x = 0;
#if defined(__ARM_NEON) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    // use NEON explicitly, since the loop below is not vectorised at lower optimisation levels
    for (; x + 16 <= width; x += 16)
      vst1q_u8(dst + x, vld2q_u8(src + 2 * x).val[1]);
#endif
    constexpr size_t high_byte = (__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__) ? 1 : 0;
    for (; x < width; x++)
      dst[x] = src[2 * x + high_byte];
  }
}
