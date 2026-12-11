"""Prepare the YOLOv8 resources used by the pinned BM1684X EP examples."""
import argparse
import hashlib
import importlib.util
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile

COMMON = "open@sophgo.com:sophon-demo/common/"
MODELS = "open@sophgo.com:sophon-demo/YOLOv8_plus_det/BM1684X.tar.gz"
MODEL = "yolov8s_int8_1b.bmodel"
MODEL_SHA = "b09b7c5bc0a8c18c67f839c33551ba35fa37748d10eafb6a8f9d41ee87f086b4"
NAMES_SHA = "0f36cd339dc48f84d65b4d983dc0df8259db3a8ecabaae93a520d01ad30ff510"
VIDEO_SHA = "dfd39ae2aff14f43bb170a64f751b4268faaafb782a870c74a327dc82134ac9f"
# Representative files and the number of images in the official full-mode datasets.
DATASETS = (
    ("test", "test.tar.gz", "zidane.jpg", "8539d0bdd99052c431e19a9d40c7c354d8ba29ba48044d589bc6e1a040be5536", "*.jpg", 4),
    ("coco128", "coco128.tar.gz", "000000000009.jpg", "3b0bb6bebad60a3329f1e3484434872e86998aeb7750d779b308e4a064868c2c", "*.jpg", 128),
    ("coco", "coco_val2017_1000.tar.gz", "instances_val2017_1000.json", "204591743cb9308605d1bb245be6d1811140cfb3d10ae37a7b0afb7d5b72d661", "val2017_1000/*.jpg", 1000),
)


def matches(path, expected):
    if not path.is_file():
        return False
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest() == expected


def download(url, directory):
    if importlib.util.find_spec("dfss") is None:
        subprocess.run([sys.executable, "-m", "pip", "install", "dfss"], check=True)
    subprocess.run([sys.executable, "-m", "dfss", "--url=" + url], cwd=directory, check=True)
    return directory / url.rsplit("/", 1)[1]


def prepare_file(path, url, expected):
    if matches(path, expected):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".ep-download-") as temp:
        result = download(url, Path(temp))
        if not matches(result, expected):
            raise ValueError(f"SHA256 mismatch for {url}; expected {expected}")
        result.replace(path)


def complete(directory, required, pattern, minimum):
    return (all(matches(directory / name, digest) for name, digest in required.items())
            and (not minimum or sum(1 for f in directory.glob(pattern) if f.is_file() and f.stat().st_size) >= minimum))


def prepare_bundle(directory, url, required, pattern="", minimum=0, *, selected_only=False):
    if complete(directory, required, pattern, minimum):
        return
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory, prefix=".ep-download-") as temp:
        stage = Path(temp) / "unpacked"
        stage.mkdir()
        archive = download(url, Path(temp))
        # Only copy regular files from this resource tree; ignore archive metadata
        # and never follow member links or absolute/parent paths.
        with tarfile.open(archive, "r:gz") as package:
            for item in package:
                name = PurePosixPath(item.name)
                if not item.isfile() or ".." in name.parts or not name.parts or name.parts[0] != directory.name:
                    continue
                relative = PurePosixPath(*name.parts[1:])
                if selected_only and str(relative) not in required:
                    continue
                output = stage / relative
                output.parent.mkdir(parents=True, exist_ok=True)
                with package.extractfile(item) as source, output.open("xb") as target:
                    shutil.copyfileobj(source, target, length=1024 * 1024)
        if not complete(stage, required, pattern, minimum):
            raise ValueError(f"Incomplete archive or SHA256 mismatch: {url}")

        for source in stage.rglob("*"):
            if not source.is_file():
                continue
            target = directory / source.relative_to(stage)
            target.parent.mkdir(parents=True, exist_ok=True)
            # Only known-good replacements supersede existing assets. Other
            # official bundle members fill gaps without changing custom files.
            if source.relative_to(stage).as_posix() in required or not target.is_file() or not target.stat().st_size:
                source.replace(target)


def prepare(sample, showcase):
    datasets = sample / "datasets"
    names = datasets / "coco.names"
    prepare_file(names, COMMON + names.name, NAMES_SHA)
    if not showcase:
        video = datasets / "test_car_person_1080P.mp4"
        prepare_file(video, COMMON + video.name, VIDEO_SHA)
        for folder, archive, filename, digest, pattern, count in DATASETS:
            prepare_bundle(datasets / folder, COMMON + archive, {filename: digest}, pattern, count)
        print(video)
    required = {MODEL: MODEL_SHA}
    if not showcase:
        required["yolov8s_fp32_1b.bmodel"] = "220740a9c9194cbbb9f413ca5b84a95d6cd2f5e5e6a968219cad0fabe1c226f9"
    model_dir = sample / "models/BM1684X"
    prepare_bundle(model_dir, MODELS, required, "*.bmodel", 0 if showcase else 16, selected_only=showcase)
    print(names)
    print(model_dir / MODEL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("--showcase", action="store_true")
    args = parser.parse_args()
    try:
        prepare(args.sample, args.showcase)
    except (OSError, ValueError, tarfile.TarError, EOFError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Resource preparation failed: {exc}")
