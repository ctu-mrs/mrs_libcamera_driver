#pragma once
#include <string>

namespace libcamera
{
class PixelFormat;
class StreamFormats;
} // namespace libcamera

enum class FormatType
{
  NONE,
  RAW,
  COMPRESSED,
};

std::string
get_ros_encoding(const libcamera::PixelFormat &pixelformat);

FormatType
format_type(const libcamera::PixelFormat &pixelformat);

// 16 bit variant of an 8 bit format, invalid if there is none
libcamera::PixelFormat
get_16bit_variant(const libcamera::PixelFormat &pixelformat);

libcamera::StreamFormats
get_common_stream_formats(const libcamera::StreamFormats &formats);
