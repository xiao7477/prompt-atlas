#!/usr/bin/env python3
"""Create a verified portable snapshot of the Style Prompts library."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory


DEFAULT_SOURCE = (
    Path(__file__).resolve().parents[1]
    / "libraries/style-prompts/style-prompts.aigclibrary"
)


def indexed_file(source: Path, name: str) -> bytes:
    parts = name.split("/")
    if not all(part and part not in {".", ".."} and "\\" not in part for part in parts):
        raise ValueError(f"资源路径无效：{name}")
    path = source
    for part in parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"库内资源不能是软链接：{name}")
    return path.read_bytes()


def stage_snapshot(source: Path, destination: Path) -> int:
    source = source.resolve(strict=True)
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if destination.parent.resolve().is_relative_to(source):
        raise ValueError("快照目标必须位于源库之外")

    header_bytes = indexed_file(source, "library.json")
    header = json.loads(header_bytes)
    if (header.get("format"), header.get("formatVersion"), header.get("resourceType")) != (
        "aigc-library", 2, "prompt"
    ):
        raise ValueError("来源必须是 v2 提示词库")
    index_bytes = indexed_file(source, "index.json")
    if hashlib.sha256(index_bytes).hexdigest() != header.get("indexSha256"):
        raise ValueError("index.json 与库清单的校验值不一致")
    entries = json.loads(index_bytes)["entries"]
    paths = {entry["path"] for entry in entries}
    if len(paths) != len(entries) or "folders.json" not in paths:
        raise ValueError("库索引包含重复路径或缺少 folders.json")
    if paths.intersection({"library.json", "index.json"}):
        raise ValueError("索引包含保留文件名")

    with TemporaryDirectory(prefix=".style-prompts-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "snapshot"
        stage.mkdir()
        for entry in entries:
            name = entry["path"]
            contents = indexed_file(source, name)
            if len(contents) != entry["sizeBytes"] or hashlib.sha256(contents).hexdigest() != entry["sha256"]:
                raise ValueError(f"资源校验失败：{name}")
            output = stage / name
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(contents)

        if indexed_file(source, "library.json") != header_bytes or indexed_file(source, "index.json") != index_bytes:
            raise ValueError("备份期间源库有更新，请重试")
        (stage / "library.json").write_bytes(header_bytes)
        (stage / "index.json").write_bytes(index_bytes)
        stage.rename(destination)

    return len(entries)


def main() -> None:
    parser = argparse.ArgumentParser(description="从 Workbench 风格库生成经过校验的备份快照。")
    parser.add_argument("destination", type=Path, help="尚不存在的本地快照目录")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="源库路径或 Prompt Atlas 的本地软链接")
    args = parser.parse_args()
    try:
        count = stage_snapshot(args.source, args.destination)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"备份失败：{error}\n")
    print(f"已校验 {count} 个索引文件，快照位于 {args.destination}")


if __name__ == "__main__":
    main()
