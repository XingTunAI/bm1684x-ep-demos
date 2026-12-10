#include "../device.hpp"

int main() try {
    int count = 0;
    check(bm_dev_getcount(&count), "bm_dev_getcount");
    std::cout << "devices=" << count << '\n';
    for (int id = 0; id < count; ++id) {
        Device card(id);
        unsigned chip = 0;
        check(bm_get_chipid(card.handle, &chip), "bm_get_chipid");
        std::cout << "device=" << id << " chip_id=0x" << std::hex << chip << std::dec << '\n';
    }
    return count > 0 ? 0 : 1;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
