#include "../device.hpp"
#include <bmcv_api_ext.h>
#include <cmath>
#include <cstdlib>
#include <memory>
#include <vector>

// 编码器读卡上的 YUV420P 图，返回主机 JPEG 码流。解码器将码流还原为设备图像。
struct Image {
    bm_image value{};
    ~Image() { if (value.image_private) bm_image_destroy(value); }
    Image() = default;
    Image(const Image&) = delete;
};

int main(int argc, char** argv) try {
    if (argc != 2) throw std::invalid_argument("Usage: jpeg DEVICE");
    Device card(device_id(argv[1]));
    constexpr int w = 256, h = 256;
    Image input, decoded;
    check(bm_image_create(card.handle, h, w, FORMAT_YUV420P, DATA_TYPE_EXT_1N_BYTE, &input.value),
          "bm_image_create");
    check(bm_image_alloc_dev_mem(input.value, BMCV_HEAP_ANY), "bm_image_alloc_dev_mem");
    std::vector<unsigned char> y(w*h), chroma(w*h/4, 128);
    for (int row = 0; row < h; ++row)
        for (int x = 0; x < w; ++x) y[row*w+x] = x < w/2 ? 48 : 192;
    void* planes[] = {y.data(), chroma.data(), chroma.data()};
    check(bm_image_copy_host_to_device(input.value, planes), "upload YUV");
    void* jpeg = nullptr;
    size_t bytes = 0;
    auto status = bmcv_image_jpeg_enc(card.handle, 1, &input.value, &jpeg, &bytes, 85);
    std::unique_ptr<void, decltype(&std::free)> host_buffer(jpeg, std::free);
    check(status, "bmcv_image_jpeg_enc");
    check(bmcv_image_jpeg_dec(card.handle, &jpeg, &bytes, 1, &decoded.value), "bmcv_image_jpeg_dec");
    if (decoded.value.width != w || decoded.value.height != h)
        throw std::runtime_error("JPEG dimensions changed");

    // 解码输出的行跨度及平面数由 SDK 决定，依据返回值分配主机内存。
    int sizes[4]{}, strides[4]{};
    check(bm_image_get_byte_size(decoded.value, sizes), "bm_image_get_byte_size");
    check(bm_image_get_stride(decoded.value, strides), "bm_image_get_stride");
    std::vector<unsigned char> storage[4];
    void* returned[4]{};
    for (int i = 0; i < bm_image_get_plane_num(decoded.value); ++i) {
        storage[i].resize(sizes[i]);
        returned[i] = storage[i].data();
    }
    check(bm_image_copy_device_to_host(decoded.value, returned), "download JPEG pixels");
    int left = storage[0].at(128 * strides[0] + 64);
    int right = storage[0].at(128 * strides[0] + 192);
    if (std::abs(left - 48) > 4 || std::abs(right - 192) > 4)
        throw std::runtime_error("JPEG luminance mismatch");
    std::cout << "encoded_bytes=" << bytes << " decoded=256x256 Y=" << left << "," << right << '\n';
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
