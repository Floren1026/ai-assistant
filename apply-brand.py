"""Apply local branding to the v1.2.1 web, backend and installed Electron client."""
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent
NAME = b"Just A Rather Very Intelligent System"
UPSTREAM = b"https://github.com/Open-LLM-VTuber/Open-LLM-VTuber-Web"
PROJECT = b"https://github.com/Floren1026/ai-assistant"


def frontend(data, bundle=False):
    for old in (b"Open LLM VTuber", b"Open-LLM-VTuber", b"Open-LLM-Vtuber"):
        for suffix in (b'"', b"</title>", b' Frontend"', ' 前端"'.encode()):
            data = data.replace(old + suffix, NAME + (b'"' if suffix.endswith(b'"') else suffix))
    data = (
        data.replace(UPSTREAM + b'"', PROJECT + b'"')
        .replace(b'https://docs.llmvtuber.com"', PROJECT + b'/blob/main/README.md"')
        .replace(UPSTREAM + b'/blob/main/LICENSE"', PROJECT + b'/blob/main/README.md#%E8%87%B4%E8%B0%A2"')
        .replace(b' Open LLM VTuber Team"', b' Floren1026 (JARVIS)"')
        .replace('查看许可证'.encode(), '第三方许可与致谢'.encode())
        .replace(b'"View License"', b'"Third-party notices"')
    )
    if bundle:
        marker = b"\n;(() => {\n  const button = document.createElement('button');\n  button.id = 'jarvis-task-launcher';"
        if marker in data:
            data = data.split(marker, 1)[0]
        data += b'\n' + (ROOT / "task-launcher.js").read_bytes()
    return data


def brand_asar(path):
    original = path.read_bytes()
    marker, header_size, _, json_size = struct.unpack_from("<4I", original)
    if marker != 4 or 16 + json_size > 8 + header_size:
        raise ValueError("Invalid Electron ASAR header")
    header = json.loads(original[16:16 + json_size])
    contents = original[8 + header_size:]
    changed = bytearray()
    renderer = header["files"]["out"]["files"]["renderer"]["files"]
    targets = [renderer["index.html"]]
    targets.extend(entry for name, entry in renderer["assets"]["files"].items()
                   if name.startswith("index-") and name.endswith(".js"))
    for entry in targets:
        offset = int(entry["offset"])
        old = contents[offset:offset + entry["size"]]
        new = frontend(old, bundle=entry is not renderer["index.html"])
        if new == old:
            continue
        entry.update(offset=str(len(contents) + len(changed)), size=len(new))
        if "integrity" in entry:
            size = entry["integrity"]["blockSize"]
            entry["integrity"].update(
                hash=hashlib.sha256(new).hexdigest(),
                blocks=[hashlib.sha256(new[i:i + size]).hexdigest()
                        for i in range(0, len(new), size)],
            )
        changed.extend(new)
    if changed:
        encoded = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode()
        padded = encoded + bytes(-len(encoded) % 4)
        temp = path.with_suffix(".asar.tmp")
        with temp.open("wb") as output:
            output.write(struct.pack("<4I", 4, len(padded) + 8, len(padded) + 4, len(encoded)))
            output.write(padded)
            output.write(contents)
            output.write(changed)
        temp.replace(path)


def update(path, transform):
    data = path.read_bytes()
    updated = transform(data)
    if updated != data:
        path.write_bytes(updated)


if __name__ == "__main__":
    web = ROOT / "vtuber/frontend"
    update(web / "index.html", frontend)
    for path in web.glob("assets/main-*.js"):
        update(path, lambda data: frontend(data, bundle=True))
    for relative in ("run_server.py", "src/open_llm_vtuber/server.py"):
        update(ROOT / "vtuber" / relative, lambda data: data.replace(
            b'Open-LLM-VTuber Server"', NAME + b'"'
        ).replace(b"Open-LLM-VTuber, version", NAME + b", version"))
    asar = ROOT / "vtuber-desktop/resources/app.asar"
    if asar.is_file():
        brand_asar(asar)
