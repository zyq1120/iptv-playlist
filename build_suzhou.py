#!/usr/bin/env python3
"""Build Suzhou (Anhui) China Mobile / China Telecom optimized playlist.

Base: iptv.m3u (daily-verified main list), China groups only.
One file, two sections distinguished by channel-name suffix so players
that merge same-name channels (Aptv) keep them apart.

Ranking is measured, not inferred (2026-12-22 rework):
- ·移动 : ranked by real playback measured on the Suzhou China Mobile
  broadband itself (NanoPi R5C router probe, 1331 lines): playable
  lines first by segment download speed, then playlist-only lines,
  then unmeasured new lines, measured-dead lines last.
  Data: suzhou_measured.json (url -> probe result, keyed by URL so
  daily rebuilds keep the ranking; new URLs are unmeasured).
  Note: all 188 IPv6 lines measured unplayable even on Mobile, so
  they naturally sink to the bottom.
- ·电信 : no Telecom observation point available, so ranked by the
  hosting network of each source, measured via DoH + ASN lookup
  (host_isp_cache.json, 2026-12-22): Telecom-hosted first, then CDN,
  Unicom, other domestic, overseas, Mobile-hosted last.
  China Mobile IPv6 (2409:) lines are excluded entirely.

Up to 3 lines per channel per section. Suzhou local channels
(live.ahsz.tv official) pinned first in both sections; still not
verified playable (empty reply from build host and not yet measured
on the router) - test on Suzhou networks.
"""
import re, json, collections, pathlib

BASE = pathlib.Path(__file__).parent
lines = (BASE / "iptv.m3u").read_text(encoding="utf-8", errors="ignore").splitlines()

measured = {}
mpath = BASE / "suzhou_measured.json"
if mpath.exists():
    measured = json.loads(mpath.read_text(encoding="utf-8")).get("results", {})

host_isp = {}
hpath = BASE / "host_isp_cache.json"
if hpath.exists():
    host_isp = json.loads(hpath.read_text(encoding="utf-8"))

entries = []
for i, l in enumerate(lines):
    if l.startswith("#EXTINF") and i + 1 < len(lines):
        url = lines[i + 1].strip()
        if not url.startswith("http"):
            continue
        name = l.rsplit(",", 1)[-1].strip()
        m = re.search(r'group-title="([^"]*)"', l)
        group = m.group(1) if m else ""
        entries.append((name, group, l, url))

entries = [e for e in entries if e[1].startswith("中国")]

def host_of(url):
    m = re.match(r"https?://(\[[^\]]+\]|[^/:]+)", url)
    return m.group(1).lower().strip("[]") if m else ""

def isp_class(url):
    """Hosting-network class of a source, from measured ASN cache."""
    host = host_of(url)
    if ":" in host:  # IPv6 literal, by allocation block
        if host.startswith("2409:"):
            return "移动"
        if host.startswith("240e:"):
            return "电信"
        if host.startswith("2408:"):
            return "联通"
        return "其他IPv6"
    info = host_isp.get(host)
    return info.get("isp", "未知") if info else "未知"

# Telecom section: prefer sources hosted on Telecom's own network.
TELECOM_RANK = {"电信": 0, "CDN": 1, "多线": 1, "联通": 2, "其他国内": 3,
                "未知": 4, "海外": 5, "其他IPv6": 5, "移动": 6}

def key_mobile(url):
    r = measured.get(url)
    if r is None:
        # unmeasured (new since last router probe): middle, by hosting
        return (2, TELECOM_RANK.get(isp_class(url), 4), 0)
    if r["seg"] in (200, 206) and r["bytes"] > 0:
        return (0, -r["speed"], r["ptime"])      # playable, fastest first
    if r["code"] == 200:
        return (1, r["ptime"], 0)                # playlist opens, segment fails
    return (3, 0, 0)                             # measured dead

def key_telecom(url):
    if host_of(url).startswith("2409:"):
        return None                              # Mobile IPv6 excluded
    r = measured.get(url)
    dead = 1 if (r and r["code"] != 200) else 0  # dead on Mobile likely dead anywhere
    return (dead, TELECOM_RANK.get(isp_class(url), 4))

by_channel = collections.OrderedDict()
for name, group, extinf, url in entries:
    by_channel.setdefault(name, {"group": group, "items": []})
    if url not in [u for _, u in by_channel[name]["items"]]:
        by_channel[name]["items"].append((extinf, url))

order = {n: i for i, n in enumerate(by_channel)}
names = sorted(by_channel.keys(),
               key=lambda n: (0 if "安徽" in n else 1, order[n]))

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
for suffix, keyfn, label in [("·移动", key_mobile, "mobile"),
                             ("·电信", key_telecom, "telecom")]:
    count = chans = 0
    for name, url in SUZHOU_LOCAL:
        out.append(f'#EXTINF:-1 tvg-id="{name}" group-title="宿州本地{suffix}",{name}{suffix}')
        out.append(url); count += 1; chans += 1
    for name in names:
        items = [(keyfn(u), e, u) for e, u in by_channel[name]["items"]]
        items = [x for x in items if x[0] is not None]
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
