// One independent decode/analysis pipeline per process; encoding is optional.
#include "yolov8_det.hpp"
#include "json.hpp"
#include "snapshot.hpp"
#include <chrono>
#include <cstdio>
#include <iomanip>
#include <sstream>
#include <sys/stat.h>
#include <csignal>
#include <cmath>
#include <thread>
#include <stdexcept>
#include <sys/statvfs.h>
#include <unistd.h>

using json = nlohmann::json;
using Clock = std::chrono::steady_clock;
static volatile std::sig_atomic_t stopped = 0;
static void stop_handler(int) { stopped = 1; }
static double monotonic_seconds(Clock::time_point t) {
    return std::chrono::duration<double>(t.time_since_epoch()).count();
}
static double ms(Clock::time_point a, Clock::time_point b) {
    return std::chrono::duration<double, std::milli>(b - a).count();
}
static double stage_ms(TimeStamp* ts, const std::string& name) {
    const auto found = ts->records_.find(name);
    if (found == ts->records_.end() || found->second->size() != 2)
        throw std::runtime_error("Missing inference stage timestamps: " + name);
    const auto& times = *found->second;
    return std::chrono::duration<double, std::milli>(times[1] - times[0]).count();
}

// Keep the initial pair at its original location too, without running the JPU twice.
static void copy_jpeg(const std::string& source, const std::string& destination) {
    std::ifstream input(source, std::ios::binary);
    std::ofstream output(destination, std::ios::binary);
    output.exceptions(std::ios::badbit | std::ios::failbit);
    output << input.rdbuf();
    output.close();
}

// A stream owns its new events directory. The JSON rename is the commit
// point: consumers see neither a partial JSON nor incomplete JPEG files.
static std::string publish_event(const std::string& output, bm_image image, bmcv_rect_t roi,
                                 const json& snapshot, size_t frame, size_t source_frame,
                                 double fps, double captured_at, bool first_snapshot) {
    std::ostringstream name;
    name << "frame-" << std::setfill('0') << std::setw(12) << frame;
    const std::string stem = name.str();
    const std::string base = output + "/events/";
    const std::string metadata = stem + ".json";
    const std::string full = stem + ".jpg", crop = stem + "-roi.jpg";
    json event = snapshot;
    event["frame"] = frame;
    event["source_frame"] = source_frame;
    event["source_time_s"] = frame / fps;
    event["captured_monotonic_s"] = captured_at;
    event["image"] = full;
    event["roi"] = crop;
    try {
        save_device_jpeg(image, {0, 0, image.width, image.height}, base + full);
        save_device_jpeg(image, roi, base + crop);
        if (first_snapshot) {
            copy_jpeg(base + full, output + "/snapshot.jpg");
            copy_jpeg(base + crop, output + "/snapshot-roi.jpg");
        }
        std::ofstream file(base + metadata + ".tmp");
        file.exceptions(std::ios::badbit | std::ios::failbit);
        file << event.dump() << '\n';
        file.close();
        if (std::rename((base + metadata + ".tmp").c_str(), (base + metadata).c_str()) != 0)
            throw std::runtime_error("Cannot publish event " + metadata);
    } catch (...) {
        std::remove((base + metadata + ".tmp").c_str());
        std::remove((base + full).c_str());
        std::remove((base + crop).c_str());
        throw;
    }
    return "events/" + metadata;
}

int main(int argc, char** argv) {
    std::signal(SIGTERM, stop_handler);
    std::signal(SIGINT, stop_handler);
    cv::CommandLineParser args(argc, argv,
        "{help h||}{input||local video}{bmodel||model}{classnames||names}"
        "{device|0|device ID}{output||existing unique output directory}"
        "{mode|encode|analysis or encode}{snapshot_class||save the first class match above 0.5 per stream}"
        "{event_interval|0|minimum seconds between class events; 0 keeps first snapshot only}"
        "{image_path|bgr|bgr baseline, yuv, or device-bgr}"
        "{transfer_lock||optional per-run output transfer gate file}"
        "{output_buffer|baseline|baseline or reuse}"
        "{score_gate|off|off or on}{score_gate_model||auxiliary ReduceMax model}"
        "{gate_merge_budget_kib|64|extra bytes allowed for merged reads, KiB}"
        "{fps|25|source/analysis/output target FPS}{bitrate|4000|output kbps}{output_codec|h264|h264 or hevc}"
        "{conf|0.25|confidence}{nms|0.7|NMS}");
    if (args.has("help")) { args.printMessage(); return 0; }
    try {
        const auto input = args.get<std::string>("input");
        const auto model = args.get<std::string>("bmodel");
        const auto names = args.get<std::string>("classnames");
        const auto output = args.get<std::string>("output");
        const auto mode = args.get<std::string>("mode");
        if (mode != "analysis" && mode != "encode") throw std::runtime_error("Invalid mode");
        const bool encode = mode == "encode";
        const auto image_path = args.get<std::string>("image_path");
        if (image_path != "bgr" && image_path != "yuv" && image_path != "device-bgr") throw std::runtime_error("Invalid image_path");
        const bool yuv = image_path != "bgr";
        if (encode && yuv) throw std::runtime_error("YUV path currently supports analysis only");
        const int device = args.get<int>("device"), bitrate = args.get<int>("bitrate");
        const double fps = args.get<double>("fps");
        if (!args.check() || device < 0 || bitrate < 1 || !std::isfinite(fps) || fps <= 0)
            throw std::runtime_error("Invalid arguments");
        for (const auto& file : {input, model, names})
            if (file.empty() || access(file.c_str(), R_OK))
                throw std::runtime_error("Cannot read input/model/class names");
        if (output.empty() || access(output.c_str(), W_OK))
            throw std::runtime_error("Output directory must exist and be writable");
        if (access((output + "/output.mp4").c_str(), F_OK) == 0)
            throw std::runtime_error("Refusing to overwrite existing video");
        YoloV8_det net(model, names, device, args.get<float>("conf"), args.get<float>("nms"));
        const auto snapshot_class = args.get<std::string>("snapshot_class");
        const int snapshot_id = net.class_index(snapshot_class);
        if (!snapshot_class.empty() && snapshot_id < 0)
            throw std::runtime_error("Unknown snapshot class: " + snapshot_class);
        const double event_interval = args.get<double>("event_interval");
        if (!args.check() || !std::isfinite(event_interval) || event_interval < 0 ||
            (event_interval > 0 && snapshot_class.empty()))
            throw std::runtime_error("event_interval requires a finite nonnegative value and an event class");
        if (event_interval > 0 && ::mkdir((output + "/events").c_str(), 0755) != 0)
            throw std::runtime_error("Cannot create a new events directory");
        bool snapshot_saved = false;
        size_t event_count = 0;
        auto last_event = Clock::time_point{};
        const auto output_buffer = args.get<std::string>("output_buffer");
        if (output_buffer != "baseline" && output_buffer != "reuse") throw std::runtime_error("Invalid output_buffer");
        net.reuse_output_buffers = output_buffer == "reuse";
        const auto gate = args.get<std::string>("score_gate");
        const int merge = args.get<int>("gate_merge_budget_kib");
        if ((gate != "off" && gate != "on") || merge < 0 || merge > 1024)
            throw std::runtime_error("Invalid score gate settings");
        net.score_gate_enabled = gate == "on";
        net.score_gate_sparse_cpu = net.score_gate_enabled;
        net.score_gate_merge_budget_kib = merge;
        net.score_gate_model = args.get<std::string>("score_gate_model");
        net.initialize_score_gate();
        net.transfer_lock_path = args.get<std::string>("transfer_lock");
        if (net.batch_size != 1) throw std::runtime_error("This baseline requires a 1-batch model");
        cv::VideoCapture cap(input, cv::CAP_FFMPEG, device);
        if (!cap.isOpened()) throw std::runtime_error("Decoder open failed");
        if (yuv && (!cap.set(cv::CAP_PROP_OUTPUT_YUV, 1) || cap.get(cv::CAP_PROP_OUTPUT_YUV) != 1))
            throw std::runtime_error("Decoder does not support YUV output");
        const int width = static_cast<int>(cap.get(cv::CAP_PROP_FRAME_WIDTH));
        const int height = static_cast<int>(cap.get(cv::CAP_PROP_FRAME_HEIGHT));
        if (width != 1920 || height != 1080 || std::abs(cap.get(cv::CAP_PROP_FPS) - fps) > 0.05)
            throw std::runtime_error("Video must match 1920x1080 and target FPS");
        cv::VideoWriter writer;
        const auto codec = args.get<std::string>("output_codec");
        if (codec != "h264" && codec != "hevc") throw std::runtime_error("Invalid output codec");
        const auto fourcc = codec == "hevc" ? cv::VideoWriter::fourcc('h','v','c','1') :
                                              cv::VideoWriter::fourcc('H','2','6','4');
        const std::string enc = "bitrate=" + std::to_string(bitrate) + ":gop_preset=2";
        if (encode && !writer.open(output + "/output.mp4", fourcc,
                         fps, cv::Size(width, height), enc, true, device))
            throw std::runtime_error("Encoder open failed");
        std::ofstream detections(output + "/detections.jsonl");
        detections.exceptions(std::ios::failbit | std::ios::badbit);
        const auto start = Clock::now();
        size_t frame = 0, pass_frames = 0;
        while (!stopped) {
            const auto due = start + std::chrono::duration_cast<Clock::duration>(
                std::chrono::duration<double>(frame / fps));
            std::this_thread::sleep_until(due);
            if (stopped) break;
            if (frame % 25 == 0) {
                struct statvfs disk;
                if (statvfs(output.c_str(), &disk) ||
                    static_cast<double>(disk.f_bavail) * disk.f_frsize < 512.0 * 1024 * 1024)
                    throw std::runtime_error("Less than 512 MiB free; stopping output");
            }
            const auto before_decode = Clock::now();
            cv::Mat mat;
            cap >> mat;
            if (mat.empty()) {
                if (!pass_frames) throw std::runtime_error("Video returned no frames");
                cap.release();
                if (!cap.open(input, cv::CAP_FFMPEG, device))
                    throw std::runtime_error("Cannot reopen video at EOF");
                if (yuv && !cap.set(cv::CAP_PROP_OUTPUT_YUV, 1))
                    throw std::runtime_error("Cannot restore YUV output after EOF");
                pass_frames = 0;
                continue;
            }
            ++pass_frames;
            const auto after_decode = Clock::now();
            cv::Mat device_bgr;
            if (image_path == "device-bgr" && cv::bmcv::toMAT(mat, device_bgr, false) != BM_SUCCESS)
                throw std::runtime_error("Device YUV to BGR failed");
            cv::Mat& inference_mat = image_path == "device-bgr" ? device_bgr : mat;
            bm_image image;
            // The YUV decoder owns current device pixels; no CPU pixel edits occurred.
            // Keep mat alive until Detect completes and the borrowed bm_image is destroyed.
            if (cv::bmcv::toBMI(inference_mat, &image, !yuv) != BM_SUCCESS)
                throw std::runtime_error("Mat to bm_image failed");
            struct Cleanup { bm_image& image; ~Cleanup() { bm_image_destroy(image); } } cleanup{image};
            const auto after_bridge = Clock::now();
            if (image.width != width || image.height != height)
                throw std::runtime_error("Unexpected decoded image dimensions");
            if (frame == 0) std::cout << "image_path=" << image_path << " bm_image_format=" << image.image_format << std::endl;
            std::vector<bm_image> images{image};
            std::vector<YoloV8BoxVec> boxes;
            if (net.Detect(images, boxes) != 0 || boxes.size() != 1)
                throw std::runtime_error("Inference failed");
            const auto after_detect = Clock::now();
            const double pre_ms = stage_ms(net.m_ts, "yolov8 preprocess");
            const double infer_ms = stage_ms(net.m_ts, "yolov8 inference");
            const double post_ms = stage_ms(net.m_ts, "yolov8 postprocess");
            const double transfer_wait_ms = stage_ms(net.m_ts, "yolov8 transfer wait");
            const double transfer_ms = stage_ms(net.m_ts, "yolov8 output transfer");
            const double cpu_post_ms = stage_ms(net.m_ts, "yolov8 cpu postprocess");
            // Consume this frame's timestamps; avoid accumulating/erasing 4000 entries per stage.
            for (auto& item : net.m_ts->records_) item.second->clear();
            for (auto& item : net.m_ts->records_bs) item.second->clear();
            json snapshot;
            std::string event_file;
            const bool event_due = event_interval > 0 && (event_count == 0 ||
                std::chrono::duration<double>(after_detect - last_event).count() >= event_interval);
            if (!snapshot_class.empty() && (!snapshot_saved || event_due)) {
                const YoloV8Box* best = nullptr;
                for (const auto& box : boxes[0]) {
                    if (box.class_id == snapshot_id && box.score >= 0.5f && (!best || box.score > best->score))
                        best = &box;
                }
                if (best) {
                    const auto roi = snapshot_region(*best, width, height);
                    const json capture = {{"class", snapshot_class}, {"score", best->score},
                                {"box_xyxy", {best->x1, best->y1, best->x2, best->y2}},
                                {"roi_xywh", {roi.start_x, roi.start_y, roi.crop_w, roi.crop_h}},
                                {"image", "snapshot.jpg"}, {"roi", "snapshot-roi.jpg"}};
                    if (event_due) {
                        event_file = publish_event(output, image, roi, capture, frame, pass_frames - 1,
                                                   fps, monotonic_seconds(after_detect), !snapshot_saved);
                        ++event_count;
                        last_event = after_detect;
                    } else {
                        save_device_jpeg(image, {0, 0, width, height}, output + "/snapshot.jpg");
                        save_device_jpeg(image, roi, output + "/snapshot-roi.jpg");
                    }
                    if (!snapshot_saved) {
                        snapshot = capture;
                        snapshot_saved = true;
                    }
                }
            }
            const auto before_draw = Clock::now();
            if (encode) net.draw_result(mat, boxes[0]);
            const auto after_draw = Clock::now();
            if (encode) writer.write(mat); // Submission only; runner verifies video after close.
            const auto after_write = Clock::now();
            json list = json::array();
            for (const auto& box : boxes[0])
                list.push_back({{"class_id", box.class_id}, {"score", box.score},
                                {"xyxy", {box.x1, box.y1, box.x2, box.y2}}});
            json record = {{"frame", frame}, {"source_time_s", frame / fps},
                           {"completed_monotonic_s", monotonic_seconds(after_write)},
                           {"decode_ms", ms(before_decode, after_decode)},
                           {"analysis_ms", ms(after_decode, after_detect)},
                           {"image_bridge_ms", ms(after_decode, after_bridge)},
                           {"preprocess_ms", pre_ms}, {"inference_ms", infer_ms}, {"postprocess_ms", post_ms},
                           {"inference_submit_ms", net.inference_submit_ms},
                           {"inference_sync_ms", net.inference_sync_ms},
                           {"input_release_ms", net.input_release_ms},
                           {"output_allocation_ms", net.output_allocation_ms < 0 ? json(nullptr) : json(net.output_allocation_ms)},
                           {"output_copy_ms", net.output_copy_ms < 0 ? json(nullptr) : json(net.output_copy_ms)},
                           {"score_gate", gate}, {"score_gate_read_bytes", net.score_gate_metrics.total_bytes()},
                           {"score_gate_row_calls", net.score_gate_metrics.row_calls},
                           {"transfer_wait_ms", transfer_wait_ms}, {"output_transfer_ms", transfer_ms}, {"cpu_postprocess_ms", cpu_post_ms},
                           {"draw_ms", encode ? json(ms(before_draw, after_draw)) : json(nullptr)},
                           {"encode_submit_ms", encode ? json(ms(after_draw, after_write)) : json(nullptr)},
                           {"service_ms", ms(before_decode, after_write)},
                           {"schedule_lateness_ms", std::max(0.0, ms(due, before_decode))},
                           {"detections", list}};
            if (!event_file.empty()) record["event_file"] = event_file;
            if (!snapshot.is_null()) {
                record["snapshot"] = snapshot;
                record["snapshot_ms"] = ms(after_detect, before_draw);
            }
            detections << record.dump() << '\n';
            ++frame;
            if (frame % 25 == 0) detections.flush();
            std::cout << "frame=" << frame << std::endl;
        }
        writer.release();
        cap.release();
        detections.close();
        std::ofstream summary(output + "/worker_summary.json");
        summary << json({{"frames_analyzed", frame}, {"frames_submitted", encode ? frame : 0},
                         {"mode", mode}, {"snapshot_class", snapshot_class}, {"snapshot_saved", snapshot_saved},
                         {"event_interval_s", event_interval}, {"event_count", event_count},
                         {"image_path", image_path}, {"output_buffer", output_buffer},
                         {"score_gate", gate}, {"gate_merge_budget_kib", merge},
                         {"host_output_allocations", net.host_output_allocations},
                         {"device_output_allocations", net.device_output_allocations},
                         {"output_copy_bytes", net.output_copy_bytes},
                         {"device", device}, {"bitrate_kbps", bitrate},
                         {"output_codec", encode ? json(codec) : json(nullptr)}, {"target_fps", fps}, {"shutdown", "signal"}}).dump(2);
        if (!summary) throw std::runtime_error("Cannot save worker summary");
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "PIPELINE_ERROR: " << e.what() << std::endl;
        return 1;
    }
}
