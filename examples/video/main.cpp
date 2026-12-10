#include "../device.hpp"
#include <opencv2/opencv.hpp>
#include <sys/stat.h>

// 使用 SDK 的 VideoCapture/VideoWriter 重载，最后一个参数选择 BM1684X 编号。
int main(int argc, char** argv) try {
    if (argc != 5) throw std::invalid_argument("Usage: video DEVICE INPUT h264|hevc NEW_DIRECTORY");
    const int id = device_id(argv[1]);
    const std::string codec(argv[3]);
    if (codec != "h264" && codec != "hevc") throw std::invalid_argument("Expected h264 or hevc");

    cv::VideoCapture reader(argv[2], cv::CAP_FFMPEG, id);
    if (!reader.isOpened()) throw std::runtime_error("Cannot open input");
    cv::Mat bgr;
    if (!reader.read(bgr) || bgr.empty()) throw std::runtime_error("No decoded frame");
    double fps = reader.get(cv::CAP_PROP_FPS);
    if (!(fps > 0 && fps <= 240)) throw std::runtime_error("Input needs valid frame rate");
    if (::mkdir(argv[4], 0755) != 0) throw std::runtime_error("Cannot create new output directory");
    std::string output = std::string(argv[4]) + "/clip.mp4";
    int fourcc = codec == "h264" ? cv::VideoWriter::fourcc('H','2','6','4')
                                 : cv::VideoWriter::fourcc('h','v','c','1');
    cv::VideoWriter writer;
    if (!writer.open(output, fourcc, fps, bgr.size(), "bitrate=2000:gop_preset=2", true, id))
        throw std::runtime_error("Cannot open encoder");
    int submitted = 0;
    do {
        writer.write(bgr);
        ++submitted;
    } while (submitted < 25 && reader.read(bgr));
    writer.release();  // 排空编码器并完成 MP4 封装，再读回核对帧数。
    reader.release();

    cv::VideoCapture verify(output, cv::CAP_FFMPEG, id);
    int decoded = 0;
    while (verify.read(bgr)) ++decoded;
    if (decoded != submitted) throw std::runtime_error("Encoded frame count mismatch");
    std::cout << "device=" << id << " verified_frames=" << decoded << " output=" << output << '\n';
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
