#!/usr/bin/env python3
"""Build Suzhou (Anhui) China Mobile / China Telecom optimized playlist.

Base: iptv.m3u (daily-verified main list).
- China groups only (foreign sources are slow/blocked on both ISPs).
- One file, two sections distinguished by channel-name suffix so players
  that merge same-name channels (Aptv) keep them apart:
    * ·移动 : China Mobile IPv6 (2409:8087 chinamobile) first, then IPv4
    * ·电信 : IPv4 domestic CDN/domain first, Mobile IPv6 excluded entirely
- Up to 3 lines per channel per section.
- Suzhou local channels (live.ahsz.tv official) pinned first in both
  sections; NOT verified from the build host (empty reply, likely
  local-network restricted) - test on Suzhou networks.
"""
import re, collections, pathlib

BASE = pathlib.Path(__file__).parent
lines = (BASE / "iptv.m3u").read_text(encoding="utf-8", errors="ignore").splitlines()

entries = []  # (name, group, extinf, url)
for i, l in enumerate(lines):
    if l.startswith("#EXTINF") and i + 1 < len(lines):
        url = lines[i + 1].strip()
        if not url.startswith("http"):
            continue
        name = l.rsplit(",", 1)[-1].strip()
        m = re.search(r'group-title="([^"]*)"', l)
        group = m.group(1) if m else ""
        entries.append((name, group, l, url))

# China groups only
entries = [e for e in entries if e[1].startswith("中国")]

DOMESTIC_HINTS = (".cn", "cztv", "kwimgs", "qingting", "ahtv", "ahsz",
                  "hebtv", "jlntv", "hrbtv", "chinamobile", "migu", "cmvideo")

def is_mobile_v6(url):
    return "2409:" in url or "chinamobile" in url

def is_v6(url):
    return "://[" in url

def domestic(url):
    host = re.match(r"https?://(\[[^\]]+\]|[^/:]+)", url)
    host = host.group(1).lower() if host else ""
    return any(h in host or h in url.lower() for h in DOMESTIC_HINTS)

def score_mobile(url):
    if is_mobile_v6(url): return 0
    if not is_v6(url) and domestic(url): return 1
    if not is_v6(url): return 2
    return 3

def score_telecom(url):
    if is_mobile_v6(url): return 99  # excluded
    if not is_v6(url) and domestic(url): return 0
    if not is_v6(url): return 1
    return 2

by_channel = collections.OrderedDict()
for name, group, extinf, url in entries:
    by_channel.setdefault(name, {"group": group, "items": []})
    if url not in [u for _, u in by_channel[name]["items"]]:
        by_channel[name]["items"].append((extinf, url))

# Anhui channels first after Suzhou local, then original order
names = sorted(by_channel.keys(),
               key=lambda n: (0 if "安徽" in n else 1, list(by_channel).index(n)))

SUZHOU_LOCAL = [
    ("宿州新闻综合", "http://live.ahsz.tv/video/s10001-szzh/index.m3u8"),
    ("宿州公共", "http://live.ahsz.tv/video/s10001-ggpd/index.m3u8"),
    ("宿州科教", "http://live.ahsz.tv/video/s10001-kxjy/index.m3u8"),
]

def rewrite(extinf, name, suffix, group):
    extinf = re.sub(r'group-title="[^"]*"', f'group-title="{group}"', extinf)
    if "group-title=" not in extinf:
        extinf = extinf.replace(",", f' group-title="{group}",', 1)
    return extinf.rsplit(",", 1)[0] + "," + name + suffix

out = ['#EXTM3U x-tvg-url="https://iptv-org.github.io/epg.xml"']
stats = {}
for suffix, scorer, label in [("·移动", score_mobile, "mobile"),
                              ("·电信", score_telecom, "telecom")]:
    count = chans = 0
    for name, url in SUZHOU_LOCAL:
        out.append(f'#EXTINF:-1 tvg-id="{name}" group-title="宿州本地{suffix}",{name}{suffix}')
        out.append(url); count += 1; chans += 1
    for name in names:
        items = [(s, e, u) for e, u in by_channel[name]["items"]
                 if (s := scorer(u)) < 99]
        items.sort(key=lambda x: x[0])
        items = items[:3]
        if not items:
            continue
        chans += 1
        for _, extinf, url in items:
            out.append(rewrite(extinf, name, suffix,
                               by_channel[name]["group"] + suffix))
            out.append(url); count += 1
    stats[label] = (chans, count)

dest = BASE / "iptv-suzhou-mobile-telecom.m3u"
dest.write_text("\n".join(out) + "\n", encoding="utf-8")
print(dest, stats, "total lines", len(out))
