#!/usr/bin/env python3
"""Build the Hiddify subscription from maintained public upstream feeds."""

import base64
import binascii
from pathlib import Path
from urllib.request import Request, urlopen


SOURCES = (
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mci/sub_1.txt",
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mci/sub_2.txt",
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mci/sub_3.txt",
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mci/sub_4.txt",
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mtn/sub_1.txt",
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mtn/sub_2.txt",
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mtn/sub_3.txt",
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mtn/sub_4.txt",
    "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/all/configs.txt",
    "https://raw.githubusercontent.com/MahanKenway/Pusheen-V2Ray/main/subscriptions/all.txt",
    "https://raw.githubusercontent.com/MatinGhanbari/v2ray-configs/main/subscriptions/v2ray/all_sub.txt",
    "https://raw.githubusercontent.com/barry-far/V2ray-Config/main/All_Configs_Sub.txt",
    "https://raw.githubusercontent.com/NiREvil/vless/main/sub/cf-for-pattng.txt",
    "https://raw.githubusercontent.com/Z-ikko/ZikkO-Vpn-configs/main/sub/all.txt",
)

SCHEMES = (
    "vless://",
    "vmess://",
    "ss://",
    "ssr://",
    "trojan://",
    "hysteria://",
    "hysteria2://",
    "hy2://",
    "tuic://",
    "socks://",
    "socks5://",
    "wireguard://",
)
MAX_SOURCE_BYTES = 32 * 1024 * 1024


def fetch(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "MahsaUnifiedSubscription/1.0"})
    with urlopen(request, timeout=45) as response:
        content = response.read(MAX_SOURCE_BYTES + 1)
    if len(content) > MAX_SOURCE_BYTES:
        raise ValueError(f"Upstream feed exceeds size limit: {url}")
    return content


def payload_variants(payload: bytes):
    queue = [payload]
    seen = set()
    while queue:
        current = queue.pop()
        if current in seen:
            continue
        seen.add(current)
        yield current

        compact = b"".join(current.split())
        if compact:
            try:
                queue.append(base64.b64decode(compact, validate=True))
            except (binascii.Error, ValueError):
                pass


def extract_configs(payload: bytes) -> set[str]:
    configs = set()
    for variant in payload_variants(payload):
        try:
            text = variant.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for line in text.replace("\r", "").splitlines():
            candidate = line.strip()
            if candidate.lower().startswith(SCHEMES):
                configs.add(candidate)
    return configs


def main() -> None:
    configs = set()
    for source in SOURCES:
        found = extract_configs(fetch(source))
        if not found:
            raise RuntimeError(f"No supported configuration lines found in {source}")
        configs.update(found)
        print(f"{source}: {len(found)} configurations")

    if not configs:
        raise RuntimeError("No configurations were collected; refusing to replace the feed")

    content = ("\n".join(sorted(configs)) + "\n").encode("utf-8")
    destination = Path(__file__).resolve().parents[1] / "all.txt"
    temporary = destination.with_suffix(".txt.tmp")
    temporary.write_text(base64.b64encode(content).decode("ascii") + "\n", encoding="ascii")
    temporary.replace(destination)
    print(f"Wrote {len(configs)} unique configurations to {destination}")


if __name__ == "__main__":
    main()
