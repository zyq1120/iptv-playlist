# iptv-playlist

Verified IPTV playlist, built 2026-10-31 from public sources and re-checked
with ffprobe (actually reading the video stream, not just the playlist).
Daily maintenance re-probes all IPv4 lines (20s timeout, codec_name =
playable; dead lines individually rechecked). Expansion 2026-12-22 added
144 new channels and backup lines for 91 existing channels (319 lines,
ffprobe-verified with video, from CCSH/Guovin/zbds/Collect-IPTV/iptv-org/
Free-TV/suxuang upstream lists).

- `iptv.m3u` — full list, 1751 entries, 1080 channels. Per channel, lines are
  ordered: ffprobe-verified streams first (highest resolution first), then
  playlist-only streams, then IPv6, then first-failure lines kept at the end
  (channels whose IPv4 all failed are kept, not removed, until a second
  consecutive all-fail maintenance). Same channel name is used for all its
  lines, so a player that groups by name shows them as one channel.
- `iptv-ffprobe-only.m3u` — 1641 entries: only ffprobe-verified IPv4 + IPv6.
  Use this if you only want lines that were proven playable here.
- `iptv-suzhou-mobile-telecom.m3u` — Suzhou (Anhui) optimized edition,
  China channels only, two sections in one file distinguished by channel-name
  suffix, ranked by measurement, not address-type inference (2026-12-22
  rework): `·移动` (343 channels / 535 entries) keeps only lines measured
  playable on the Suzhou China Mobile broadband itself (router probe,
  2027-01-02; segment fetched with >=10KB of real media), fastest first —
  unmeasured or measured-unplayable lines (including all IPv6, which
  measured dead there) do not enter this section; `·电信` (555 channels /
  932 entries) is ranked by each source's hosting network from measured
  DoH + ASN lookup (Telecom-hosted first, then CDN, Unicom, other domestic,
  overseas, Mobile-hosted last), with China Mobile IPv6 (2409:) excluded.
  Up to 3 lines per channel per section, Suzhou local channels
  (live.ahsz.tv official sources; measured unplayable on the Suzhou
  Mobile router 2027-01-02, kept pinned) pinned first. Regenerated from `iptv.m3u` by
  `build_suzhou.py` as part of daily maintenance.
- `aptv/line1.m3u` … `aptv/line5.m3u` — Aptv aggregated-config splits.
  Aptv does NOT merge duplicate names inside a single config (it shows 1/1),
  so: import each line file as an ordinary config, then create one
  Aggregated config selecting line1→line5 in order. Aptv then merges by
  channel name and shows multiple lines per channel. Put the 4K config
  (see below) first in the aggregated order if you want 4K as default.

## Subscription URLs (always latest)

```
https://raw.githubusercontent.com/zyq1120/iptv-playlist/main/iptv.m3u
https://raw.githubusercontent.com/zyq1120/iptv-playlist/main/iptv-ffprobe-only.m3u
https://raw.githubusercontent.com/zyq1120/iptv-playlist/main/iptv-suzhou-mobile-telecom.m3u
https://raw.githubusercontent.com/zyq1120/iptv-playlist/main/aptv/line1.m3u
https://raw.githubusercontent.com/zyq1120/iptv-playlist/main/aptv/line2.m3u
https://raw.githubusercontent.com/zyq1120/iptv-playlist/main/aptv/line3.m3u
https://raw.githubusercontent.com/zyq1120/iptv-playlist/main/aptv/line4.m3u
https://raw.githubusercontent.com/zyq1120/iptv-playlist/main/aptv/line5.m3u
```

## 4K

True 4K (3840×2160, ffprobe-verified) lives in a separate repo, because it
needs its own daily signature maintenance:

https://github.com/zyq1120/iptv-4k
```
https://raw.githubusercontent.com/zyq1120/iptv-4k/main/4k.m3u
```

## Groups

`group-title` is `Country-Type`, e.g. 中国-新闻, 中国-少儿, 中国-体育,
香港-综合, 美国-新闻, etc. IPv6 lines were not directly stream-tested here
(no public IPv6 route in the test sandbox); they are kept from two
mutually-confirming sources (fanmingming / BigBigGrandG) and should be
tested on an IPv6 network.

## Maintenance

Daily scheduled job: re-probes the list with ffprobe, re-orders
verified-first, regenerates `iptv-suzhou-mobile-telecom.m3u` by running
`python3 build_suzhou.py` after rebuilding `iptv.m3u` (and commits it
together with the other playlist files), tries to replace dead channels
from fresh upstream lists (CCSH, Guovin, best-fan, iptv-org, etc.), and
pushes only if something
changed. No broadcaster signature is regenerated from scratch; dead signed
URLs are re-sourced from upstream lists that refresh them.
