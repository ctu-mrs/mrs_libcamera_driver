#pragma once
#include <algorithm>
#include <cerrno>
#include <cstdint>
#include <fcntl.h>
#include <libcamera/base/shared_fd.h>
#include <libcamera/framebuffer.h>
#include <linux/dma-buf.h>
#include <linux/dma-heap.h>
#include <memory>
#include <sys/ioctl.h>
#include <unistd.h>
#include <vector>


// Buffers exported by the camera are uncached on the Raspberry Pi, which makes reading them slow.
// The Raspberry Pi OS links this name to the heap with cached memory that suits the camera hardware.
constexpr const char *cached_heap = "/dev/dma_heap/vidbuf_cached";

// Allocate cached buffers with the same plane layout as the exported buffers.
// Returns an empty vector and sets errno if this is not possible.
inline std::vector<std::unique_ptr<libcamera::FrameBuffer>>
allocate_cached(const std::vector<std::unique_ptr<libcamera::FrameBuffer>> &exported)
{
  const libcamera::SharedFD heap(open(cached_heap, O_RDWR | O_CLOEXEC));
  if (!heap.isValid())
    return {};

  std::vector<std::unique_ptr<libcamera::FrameBuffer>> buffers;
  for (const std::unique_ptr<libcamera::FrameBuffer> &source : exported) {
    std::vector<libcamera::FrameBuffer::Plane> planes(source->planes().begin(), source->planes().end());

    dma_heap_allocation_data allocation = {};
    allocation.fd_flags = O_RDWR | O_CLOEXEC;
    for (const libcamera::FrameBuffer::Plane &plane : planes) {
      if (plane.offset == libcamera::FrameBuffer::Plane::kInvalidOffset) {
        errno = EINVAL;
        return {};
      }
      allocation.len = std::max<uint64_t>(allocation.len, uint64_t(plane.offset) + plane.length);
    }

    if (ioctl(heap.get(), DMA_HEAP_IOCTL_ALLOC, &allocation) < 0)
      return {};

    // takes ownership of the file descriptor
    const libcamera::SharedFD fd(static_cast<int>(allocation.fd));
    for (libcamera::FrameBuffer::Plane &plane : planes)
      plane.fd = fd;
    buffers.push_back(std::make_unique<libcamera::FrameBuffer>(planes));
  }
  return buffers;
}

// Keeps the CPU cache coherent with the camera while a buffer is read.
class BufferReadAccess
{
public:
  explicit BufferReadAccess(const libcamera::FrameBuffer &buffer) : fd(buffer.planes()[0].fd.get())
  {
    sync(DMA_BUF_SYNC_START);
  }

  ~BufferReadAccess()
  {
    sync(DMA_BUF_SYNC_END);
  }

  BufferReadAccess(const BufferReadAccess &) = delete;
  BufferReadAccess &
  operator=(const BufferReadAccess &) = delete;

private:
  void
  sync(const uint64_t direction) const
  {
    dma_buf_sync args = {};
    args.flags = direction | DMA_BUF_SYNC_READ;
    while (ioctl(fd, DMA_BUF_IOCTL_SYNC, &args) < 0 && (errno == EINTR || errno == EAGAIN)) {}
  }

  const int fd;
};
