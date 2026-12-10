#include "../device.hpp"
#include <bmruntime_interface.h>
#include <cstdlib>
#include <memory>
#include <vector>

int main(int argc, char** argv) try {
    if (argc != 3) throw std::invalid_argument("Usage: inference DEVICE MODEL.bmodel");
    Device card(device_id(argv[1]));
    std::unique_ptr<void, decltype(&bmrt_destroy)> runtime(bmrt_create(card.handle), bmrt_destroy);
    if (!runtime || !bmrt_load_bmodel(runtime.get(), argv[2]))
        throw std::runtime_error("Cannot load bmodel");
    if (bmrt_get_network_number(runtime.get()) != 1) throw std::runtime_error("Expected one network");
    const char** names = nullptr;
    bmrt_get_network_names(runtime.get(), &names);
    std::unique_ptr<const char*, decltype(&std::free)> table(names, std::free);
    const auto* net = bmrt_get_network_info(runtime.get(), names[0]);
    if (!net || net->is_dynamic || net->stage_num != 1 || net->input_num != 1 || net->output_num != 1)
        throw std::runtime_error("Expected a static, single-stage model with one input and one output");

    // 用全零输入演示主机缓冲区调用。业务输入应按模型的 dtype、scale 与布局准备。
    std::vector<unsigned char> input(net->max_input_bytes[0]), output(net->max_output_bytes[0]);
    void* inputs[] = {input.data()};
    void* outputs[] = {output.data()};
    bm_shape_t shape{};
    if (!bmrt_launch_data(runtime.get(), net->name, inputs, net->stages[0].input_shapes,
                          1, outputs, &shape, 1, true))
        throw std::runtime_error("bmrt_launch_data failed");
    if (!bmrt_shape_is_same(&shape, &net->stages[0].output_shapes[0]))
        throw std::runtime_error("Unexpected output shape");
    std::cout << "network=" << net->name << " output=" << net->output_names[0] << " shape=";
    for (int i = 0; i < shape.num_dims; ++i) std::cout << (i ? "x" : "") << shape.dims[i];
    std::cout << " first_byte=" << static_cast<unsigned>(output.at(0)) << '\n';
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
