#pragma once
#include <bmcv_api_ext.h>
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string>

// VPP crops device pixels into an even-sized YUV420 surface for the JPEG encoder.
inline bmcv_rect_t snapshot_region(const YoloV8Box& box, int width, int height) {
    auto interval = [](float lo, float hi, int limit) {
        int first = std::max(0, std::min(limit - 16, static_cast<int>(std::floor(lo)) & ~1));
        int end = std::min(limit, std::max(first + 16, (static_cast<int>(std::ceil(hi)) + 1) & ~1));
        return std::make_pair(first, end - first);
    };
    auto x = interval(box.x1, box.x2, width);
    auto y = interval(box.y1, box.y2, height);
    return {x.first, y.first, x.second, y.second};
}

inline void save_device_jpeg(bm_image source, bmcv_rect_t roi, const std::string& path) {
    auto handle = bm_image_get_handle(&source);
    struct Target {
        bm_image image{};
        ~Target() { if (image.image_private) bm_image_destroy(image); }
    } target;
    if (bm_image_create(handle, roi.crop_h, roi.crop_w, FORMAT_YUV420P, DATA_TYPE_EXT_1N_BYTE,
                        &target.image) != BM_SUCCESS ||
        bm_image_alloc_dev_mem(target.image, BMCV_HEAP_ANY) != BM_SUCCESS ||
        bmcv_image_vpp_convert(handle, 1, source, &target.image, &roi) != BM_SUCCESS)
        throw std::runtime_error("VPP snapshot crop failed: " + path);
    void* jpeg = nullptr;
    size_t bytes = 0;
    auto status = bmcv_image_jpeg_enc(handle, 1, &target.image, &jpeg, &bytes, 90);
    std::unique_ptr<void, decltype(&std::free)> data(jpeg, std::free);
    if (status != BM_SUCCESS || !jpeg || !bytes)
        throw std::runtime_error("JPU encode failed: " + path);
    std::ofstream file(path, std::ios::binary);
    file.exceptions(std::ios::badbit | std::ios::failbit);
    file.write(static_cast<const char*>(jpeg), bytes);
    file.close();
}
