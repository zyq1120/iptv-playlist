#!/usr/bin/env python3
"""Build Suzhou (Anhui) China Mobile / China Telecom optimized playlist.

Base: iptv.m3u (daily-verified main list), China groups only.
One file, two sections distinguished by channel-name suffix so players
that merge same-name channels (Aptv) keep them apart.

Ranking is measured, not inferred (2026-12-22 rework):
- ·移动 : ONLY lines measured playable on the Suzhou China Mobile
  broadband itself (NanoPi R5C router probe; segment fetched with
  >=10KB of real media), fastest first, max 3 per channel. Channels
  with no playable line are removed from this section entirely
  (2026-12-22 cleanup: of 256 such channels, 53 were recovered with
  replacement sources from upstream lists re-probed on the router,
  kept in suzhou_extra.json; the other 203 stay out until a playable
  source is measured). Data: suzhou_measured.json (url -> probe
  result). Unmeasured new lines do NOT enter this section.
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
    """Mobile section: measured-playable only, fastest first."""
    r = measured.get(url)
    if r is None:
        return None                              # unmeasured: excluded
    if r["seg"] in (200, 206) and r["bytes"] >= 10000:
        return (-r["speed"], r["ptime"])
    return None                                  # measured unplayable: excluded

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

# Replacement lines recovered for channels with no playable source in
# the main list (router-probed 2026-12-22). Mobile section only.
extra = {}
epath = BASE / "suzhou_extra.json"
if epath.exists():
    extra = json.loads(epath.read_text(encoding="utf-8"))
for name, items in extra.items():
    by_channel.setdefault(name, {"group": items[0]["group"], "items": []})
    have = {u for _, u in by_channel[name]["items"]}
    for it in items:
        if it["url"] not in have:
            extinf = f'#EXTINF:-1 group-title="{it["group"]}",{name}'
            by_channel[name]["items"].append((extinf, it["url"], True))
# normalize main-list items to 3-tuples (extinf, url, is_extra)
for ch in by_channel.values():
    ch["items"] = [(e, u, x[2] if len(x) > 2 else False)
                   for x in ch["items"] for e, u in [(x[0], x[1])]]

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
        items = [(keyfn(u), e, u) for e, u, is_extra in by_channel[name]["items"]
                 if label == "mobile" or not is_extra]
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
