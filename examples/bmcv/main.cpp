#include "../device.hpp"
#include <bmcv_api_ext.h>
#include <vector>

struct GrayImage {
    bm_image image{};
    GrayImage(bm_handle_t handle, int height, int width) {
        check(bm_image_create(handle, height, width, FORMAT_GRAY, DATA_TYPE_EXT_1N_BYTE, &image),
              "bm_image_create");
    }
    ~GrayImage() { bm_image_destroy(image); }
    GrayImage(const GrayImage&) = delete;
};

int main(int argc, char** argv) try {
    if (argc != 2) throw std::invalid_argument("Usage: bmcv DEVICE");
    Device card(device_id(argv[1]));
    GrayImage src(card.handle, 256, 256), dst(card.handle, 64, 64);
    check(bm_image_alloc_dev_mem(src.image, BMCV_HEAP_ANY), "allocate source");
    check(bm_image_alloc_dev_mem(dst.image, BMCV_HEAP_ANY), "allocate destination");
    // 中心 ROI 由四条不同亮度的竖带组成。尺寸已对齐，可直接按行宽填充。
    std::vector<unsigned char> pixels(256 * 256, 16), result(64 * 64);
    for (int y = 64; y < 192; ++y)
        for (int x = 64; x < 192; ++x)
            pixels[y * 256 + x] = 50 + 50 * ((x - 64) / 32);
    void* input[] = {pixels.data()};
    void* output[] = {result.data()};
    check(bm_image_copy_host_to_device(src.image, input), "upload image");
    bmcv_rect_t roi{64, 64, 128, 128};
    check(bmcv_image_vpp_convert(card.handle, 1, src.image, &dst.image, &roi, BMCV_INTER_NEAREST),
          "bmcv_image_vpp_convert");
    check(bm_image_copy_device_to_host(dst.image, output), "download image");
    for (size_t i = 0; i < result.size(); ++i)
        if (result[i] != 50 + 50 * ((i % 64) / 16))
            throw std::runtime_error("ROI pixels do not match");
    std::cout << "verified ROI 128x128 -> 64x64, four stripes, 4096 pixels\n";
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
