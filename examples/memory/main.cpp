#include "../device.hpp"
#include <array>

int main(int argc, char** argv) try {
    if (argc != 2) throw std::invalid_argument("Usage: memory DEVICE");
    Device card(device_id(argv[1]));
    std::array<unsigned char, 4096> source{}, returned{};
    for (size_t i = 0; i < source.size(); ++i) source[i] = i % 251;

    bm_device_mem_t buffer;
    check(bm_malloc_device_byte(card.handle, &buffer, source.size()), "bm_malloc_device_byte");
    // s2d 上传，d2s 回读。两块主机数组必须至少和卡上分配的缓冲区一样大。
    auto upload = bm_memcpy_s2d(card.handle, buffer, source.data());
    auto download = upload == BM_SUCCESS ? bm_memcpy_d2s(card.handle, returned.data(), buffer) : upload;
    bm_free_device(card.handle, buffer);
    check(upload, "bm_memcpy_s2d");
    check(download, "bm_memcpy_d2s");
    if (source != returned) throw std::runtime_error("Round-trip byte mismatch");
    std::cout << "device=" << argv[1] << " verified_bytes=" << returned.size() << '\n';
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
