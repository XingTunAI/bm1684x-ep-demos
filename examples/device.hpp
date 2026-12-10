#pragma once
#include <bmlib_runtime.h>
#include <iostream>
#include <stdexcept>
#include <string>

inline void check(bm_status_t status, const char* api) {
    if (status != BM_SUCCESS)
        throw std::runtime_error(std::string(api) + " failed, SDK status " + std::to_string(status));
}

inline int device_id(const char* text) {
    std::string value(text);
    if (value.empty() || value.find_first_not_of("0123456789") != std::string::npos)
        throw std::invalid_argument("Expected a nonnegative device ID");
    return std::stoi(value);
}

// handle 属于当前进程，所有相关设备内存和图像都应在它之前释放。
struct Device {
    bm_handle_t handle = nullptr;
    explicit Device(int id) { check(bm_dev_request(&handle, id), "bm_dev_request"); }
    ~Device() { bm_dev_free(handle); }
    Device(const Device&) = delete;
    Device& operator=(const Device&) = delete;
};
