#!/usr/bin/env python3
"""Build the Hiddify subscription from maintained public upstream feeds."""

import base64
import binascii
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen


REPOSITORY_SOURCES = {
    "patterniha/Free-Configs": (
        "https://raw.githubusercontent.com/patterniha/Free-Configs/refs/heads/main/configs.txt",
    ),
    "hiddify/hiddify-app": (
        "https://raw.githubusercontent.com/hiddify/hiddify-app/refs/heads/main/test.configs/warp",
        "https://raw.githubusercontent.com/hiddify/hiddify-app/refs/heads/main/test.configs/aether",
        "https://raw.githubusercontent.com/hiddify/hiddify-app/refs/heads/main/test.configs/mahsa",
    ),
    "4n0nymou3/multi-proxy-config-fetcher": (
        "https://raw.githubusercontent.com/4n0nymou3/multi-proxy-config-fetcher/refs/heads/main/configs/proxy_configs.txt",
        "https://raw.githubusercontent.com/4n0nymou3/multi-proxy-config-fetcher/refs/heads/main/configs/hiddify/Anonymous_Serverless.jsonc",
    ),
}

SCHEMES = (
    "aether://",
    "psiphon://",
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
MAHSA_PROFILE_URL = (
    "https://raw.githubusercontent.com/hiddify/hiddify-app/refs/heads/main/test.configs/mahsa"
)
MAHSA_CHILD_URL_PREFIX = (
    "https://raw.githubusercontent.com/mahsanet/MahsaFreeConfig/refs/heads/main/"
)
SERVERLESS_PROFILE_URL = (
    "https://raw.githubusercontent.com/4n0nymou3/multi-proxy-config-fetcher/refs/heads/main/"
    "configs/hiddify/Anonymous_Serverless.jsonc"
)
SERVERLESS_PROFILE_LINK = (
    SERVERLESS_PROFILE_URL
    + "#%D8%A7%D9%86%D8%A7%D9%86%DB%8C%D9%85%D9%88%D8%B3%20%D8%B3%D8%B1%D9%88%D8%B1%D9%84%D8%B3%20"
    "%28%D9%81%D9%82%D8%B7%20%D8%A8%D8%B1%D8%AE%DB%8C%20%D8%B3%D8%A7%DB%8C%D8%AA%E2%80%8C%D9%87%D8%A7%29"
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


def extract_subscription_urls(payload: bytes) -> set[str]:
    urls = set()
    for variant in payload_variants(payload):
        try:
            text = variant.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for line in text.replace("\r", "").splitlines():
            candidate = line.strip()
            if candidate.startswith(MAHSA_CHILD_URL_PREFIX):
                urls.add(candidate)
    return urls


def main() -> None:
    configs = set()
    cutoff = datetime.now(timezone.utc) - FRESHNESS_WINDOW
    active_repositories = 0
    serverless_profile_included = False
    for repository, sources in REPOSITORY_SOURCES.items():
        last_commit = latest_default_branch_commit(repository)
        if last_commit < cutoff:
            print(f"Skipping stale repository {repository}: last commit {last_commit.isoformat()}")
            continue
        active_repositories += 1
        print(f"Including {repository}: last commit {last_commit.isoformat()}")
        for source in sources:
            payload = fetch(source)
            found = extract_configs(payload)
            if source == MAHSA_PROFILE_URL:
                child_urls = extract_subscription_urls(payload)
                if not child_urls:
                    raise RuntimeError(f"No Mahsa child feeds found in {source}")
                for child_url in sorted(child_urls):
                    child_configs = extract_configs(fetch(child_url))
                    if not child_configs:
                        raise RuntimeError(f"No supported configurations found in {child_url}")
                    found.update(child_configs)
                print(f"{source}: {len(child_urls)} Mahsa child feeds")
            elif source == SERVERLESS_PROFILE_URL:
                serverless_profile_included = True
                print(f"{source}: retained as an embedded Hiddify profile")
            if not found:
                if source == SERVERLESS_PROFILE_URL:
                    continue
                raise RuntimeError(f"No supported configuration lines found in {source}")
            configs.update(found)
            print(f"{source}: {len(found)} configurations")

    if serverless_profile_included:
        configs.add(SERVERLESS_PROFILE_LINK)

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
