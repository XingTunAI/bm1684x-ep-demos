"""Read the negotiated accelerator link from Linux sysfs."""

from pathlib import Path
import math
import re

SYSFS_CLASS = Path("/sys/class/bm-sophon")
PCI_ADDRESS = re.compile(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]")
GENERATION = {2.5: 1, 5.0: 2, 8.0: 3, 16.0: 4, 32.0: 5, 64.0: 6}


def device_link(device: int, sysfs_class: Path | None = None) -> dict:
    entry = (sysfs_class or SYSFS_CLASS) / f"bm-sophon{device}"
    resolved = entry.resolve(strict=True)
    endpoint = next((parent for parent in (resolved, *resolved.parents)
                     if PCI_ADDRESS.fullmatch(parent.name)), None)
    if endpoint is None:
        raise ValueError(f"No PCI endpoint ancestor for {entry}: {resolved}")
    speed_text = (endpoint / "current_link_speed").read_text(encoding="ascii").strip()
    width_text = (endpoint / "current_link_width").read_text(encoding="ascii").strip()
    speed_match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s+GT/s(?:\s+PCIe)?", speed_text)
    if speed_match is None or not width_text.isdecimal() or int(width_text) < 1:
        raise ValueError(f"Invalid current PCIe link for device {device}: {speed_text!r}, {width_text!r}")
    speed = float(speed_match[1])
    if not math.isfinite(speed) or speed <= 0:
        raise ValueError(f"Invalid current PCIe link speed for device {device}: {speed_text!r}")
    generation = GENERATION.get(speed)
    width = int(width_text)
    return {"device": device, "available": True, "sysfs_class_path": str(entry),
            "resolved_device_path": str(resolved), "pci_endpoint_path": str(endpoint),
            "pci_address": endpoint.name, "current_link_speed": speed_text,
            "current_link_width": width, "speed_gts": speed, "generation": generation,
            "label": f"PCIe {generation}.0 x{width}" if generation else f"PCIe {speed:g} GT/s x{width}"}
