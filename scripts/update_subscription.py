#!/usr/bin/env python3
"""Build the Hiddify subscription from maintained public upstream feeds."""

import base64
import binascii
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen


REPOSITORY_SOURCES = {
    "hiddify/hiddify-app": (
        "https://raw.githubusercontent.com/hiddify/hiddify-app/refs/heads/main/test.configs/warp",
    ),
    "patterniha/Free-Configs": (
        "https://raw.githubusercontent.com/patterniha/Free-Configs/refs/heads/main/configs.txt",
    ),
    "4n0nymou3/multi-proxy-config-fetcher": (
        "https://raw.githubusercontent.com/4n0nymou3/multi-proxy-config-fetcher/refs/heads/main/configs/proxy_configs.txt",
    ),
    "mahsanet/MahsaFreeConfig": (
        "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mci/sub_1.txt",
        "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mci/sub_2.txt",
        "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mci/sub_3.txt",
        "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mci/sub_4.txt",
        "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mtn/sub_1.txt",
        "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mtn/sub_2.txt",
        "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mtn/sub_3.txt",
        "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/main/mtn/sub_4.txt",
    ),
    "0xRadikal/Free-v2ray-Configs": (
        "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/all/configs.txt",
    ),
    "MahanKenway/Pusheen-V2Ray": (
        "https://raw.githubusercontent.com/MahanKenway/Pusheen-V2Ray/main/subscriptions/all.txt",
    ),
    "MatinGhanbari/v2ray-configs": (
        "https://raw.githubusercontent.com/MatinGhanbari/v2ray-configs/main/subscriptions/v2ray/all_sub.txt",
    ),
    "barry-far/V2ray-Config": (
        "https://raw.githubusercontent.com/barry-far/V2ray-Config/main/All_Configs_Sub.txt",
    ),
    "NiREvil/vless": (
        "https://raw.githubusercontent.com/NiREvil/vless/main/sub/cf-for-pattng.txt",
    ),
    "Z-ikko/ZikkO-Vpn-configs": (
        "https://raw.githubusercontent.com/Z-ikko/ZikkO-Vpn-configs/main/sub/all.txt",
    ),
}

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
    "warp://",
    "wireguard://",
)
MAX_SOURCE_BYTES = 32 * 1024 * 1024
FRESHNESS_WINDOW = timedelta(hours=24)


def fetch(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "MahsaUnifiedSubscription/1.0"})
    with urlopen(request, timeout=45) as response:
        content = response.read(MAX_SOURCE_BYTES + 1)
    if len(content) > MAX_SOURCE_BYTES:
        raise ValueError(f"Upstream feed exceeds size limit: {url}")
    return content


def latest_default_branch_commit(repository: str) -> datetime:
    request = Request(
        f"https://api.github.com/repos/{repository}/commits?per_page=1",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Umbrella-Emergency/1.0",
        },
    )
    with urlopen(request, timeout=45) as response:
        commits = json.loads(response.read())
    if not commits:
        raise RuntimeError(f"No commits found for {repository}")
    commit_date = commits[0]["commit"]["committer"]["date"]
    return datetime.fromisoformat(commit_date.replace("Z", "+00:00"))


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
    cutoff = datetime.now(timezone.utc) - FRESHNESS_WINDOW
    active_repositories = 0
    for repository, sources in REPOSITORY_SOURCES.items():
        last_commit = latest_default_branch_commit(repository)
        if last_commit < cutoff:
            print(f"Skipping stale repository {repository}: last commit {last_commit.isoformat()}")
            continue
        active_repositories += 1
        print(f"Including {repository}: last commit {last_commit.isoformat()}")
        for source in sources:
            found = extract_configs(fetch(source))
            if not found:
                raise RuntimeError(f"No supported configuration lines found in {source}")
            configs.update(found)
            print(f"{source}: {len(found)} configurations")

    if active_repositories == 0 or not configs:
        raise RuntimeError("No configurations were collected; refusing to replace the feed")

    content = ("\n".join(sorted(configs)) + "\n").encode("utf-8")
    destination = Path(__file__).resolve().parents[1] / "All.txt"
    temporary = destination.with_suffix(".txt.tmp")
    temporary.write_text(base64.b64encode(content).decode("ascii") + "\n", encoding="ascii")
    temporary.replace(destination)
    print(f"Wrote {len(configs)} unique configurations to {destination}")


if __name__ == "__main__":
    main()
