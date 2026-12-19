"""Copy a complete VRM 1.0 GLB into this viewer and register its relative URL."""
import argparse
import json
from pathlib import Path
import shutil
import struct
import tempfile
import os

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
ROSTER = ROOT / "roster.json"


def inspect_vrm(path):
    if path.suffix.lower() != ".vrm":
        raise ValueError("请选择 .vrm 文件")
    with path.open("rb") as stream:
        magic, version, length, size, tag = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, tag) != (b"glTF", 2, b"JSON") or length != path.stat().st_size or size > length - 20:
            raise ValueError("GLB 文件不完整")
        doc = json.loads(stream.read(size))
    vrm = doc.get("extensions", {}).get("VRMC_vrm", {})
    if vrm.get("specVersion") != "1.0" or not vrm.get("humanoid", {}).get("humanBones"):
        raise ValueError("需要包含 Humanoid 的 VRM 1.0 文件")
    if any(asset.get("uri") and not asset["uri"].startswith("data:")
           for key in ("buffers", "images") for asset in doc.get(key, [])):
        raise ValueError("请先把外部纹理和缓冲区嵌入 VRM")
    return vrm.get("meta", {}).get("name") or path.stem


def inspect_reference(path):
    with path.open("rb") as stream:
        header = stream.read(32)
    suffix = path.suffix.lower()
    if suffix == ".png" and header.startswith(b"\x89PNG\r\n\x1a\n") and header[12:16] == b"IHDR":
        return suffix
    if suffix in (".jpg", ".jpeg") and header.startswith(b"\xff\xd8\xff"):
        return suffix
    if suffix == ".webp" and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return suffix
    raise ValueError("设定图请使用 PNG、JPEG 或 WebP 文件")


def register(source, name, replace, reference=None):
    source = source.expanduser().resolve(strict=True)
    model_name = inspect_vrm(source)
    MODELS.mkdir(exist_ok=True)
    if MODELS.resolve() != MODELS or ROSTER.is_symlink():
        raise ValueError("请使用本地 models 目录及 roster.json")
    target = MODELS / source.name
    if target.is_symlink():
        raise ValueError("请移除同名符号链接")
    same = source == target
    if target.exists() and not same and not replace:
        raise FileExistsError("已有同名文件，请改名或用 --replace 明确覆盖")
    roster = json.loads(ROSTER.read_text("utf-8")) if ROSTER.exists() else []
    url = "models/" + target.name
    entry = next((e for e in roster if e["file"].casefold() == url.casefold()), None)
    if entry is None:
        entry = {}
        roster.append(entry)
    entry.update(name=name or entry.get("name") or model_name, file=url)
    image = None
    if reference is not None:
        reference = reference.expanduser().resolve(strict=True)
        suffix = inspect_reference(reference)
        image = MODELS / (target.stem + ".reference" + suffix)
        if image.is_symlink():
            raise ValueError("设定图目标不能是符号链接")
        if image.exists() and reference != image and not replace:
            raise FileExistsError("已有同名设定图，确认替换时请加 --replace")
        entry["reference"] = "models/" + image.name
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        tmp = Path(folder)
        (tmp / "roster.json").write_text(json.dumps(roster, indent=2, ensure_ascii=False) + "\n", "utf-8")
        if image and image != reference:
            shutil.copyfile(reference, tmp / image.name)
            inspect_reference(tmp / image.name)
        if not same:
            shutil.copyfile(source, tmp / source.name)
            inspect_vrm(tmp / source.name)
            os.replace(tmp / source.name, target)
        if image and image != reference:
            os.replace(tmp / image.name, image)
        os.replace(tmp / "roster.json", ROSTER)
    print(f"{entry['name']} -> {entry['file']}", entry.get("reference", ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--name", help="展示名称，默认读取 VRM 元数据")
    parser.add_argument("--replace", action="store_true", help="允许覆盖 models 内同名文件")
    parser.add_argument("--reference", "--ref", type=Path, help="同时复制 2D 设定图 (PNG/JPEG/WebP)")
    args = parser.parse_args()
    try:
        register(args.source, args.name, args.replace, args.reference)
    except (OSError, ValueError, struct.error, KeyError) as error:
        parser.error(str(error))
