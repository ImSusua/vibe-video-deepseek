#!/usr/bin/env python3
"""photo_search.py —— 找实拍照片的工具：能用实拍就用实拍（stdlib only）。

设计原则（见 references/17-visual-assets.md §2.5）：
  1. 实拍优先：能成立的镜头默认用真实照片，不是「先搜一遍再生成」；实拍真的不可得
     （虚构卡面/虚构 UI/无可用许可对应物）才退回生成，并在清单写理由。
  2. 许可先看：默认只列 CC0 / Public Domain / CC BY；BY-SA / NC / ND 默认不进，除非 --license all。
  3. 落地即登记：--download 同时写 CREDITS.md 与 manifest.json（title/author/license/url/本地路径）。

提供方：
  commons   维基共享资源（无需 key，默认）—— 覆盖最广，元数据自带许可
  pexels    需要 PEXELS_API_KEY
  pixabay   需要 PIXABAY_API_KEY
  unsplash  需要 UNSPLASH_ACCESS_KEY
  （无 key 的提供方自动跳过并提示，不报错退出）

用法：
  python3 photo_search.py "hospital corridor night" -n 12 --min-width 1600
  python3 photo_search.py "hospital corridor night" -n 12 --download 3 --out assets/real/
  python3 photo_search.py "nurse" --provider pexels -n 8
  python3 photo_search.py --example          # 看 8 组常用检索式
"""
import argparse, json, os, re, sys, time, urllib.parse, urllib.request

UA = "vibe-video-deepseek/0.6.7 (photo_search; educational use)"

# 允许的许可：短语 → 是否可直接用（True=免费商用可直接用；False=仅参考）
FREE_PAT = re.compile(r"(cc0|public domain|pd-|pdm|cc[ -]?by[ -]?[0-9.]*$|cc-by-[0-9.]+$)", re.I)
FLAG_PAT = re.compile(r"(sa|nc|nd|noncommercial|no ?deriv)", re.I)

PROVIDER_KEY = {
    "pexels": "PEXELS_API_KEY",
    "pixabay": "PIXABAY_API_KEY",
    "unsplash": "UNSPLASH_ACCESS_KEY",
}


def _get(url, headers=None, timeout=30, retries=2):
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa
            last = e
            time.sleep(1.2 * (i + 1))
    raise last


def _clean(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = s.replace("&amp;", "&").replace("&quot;", '"').replace("&#039;", "'").replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", s).strip()


def _license_ok(lic, allow_all=False):
    if allow_all:
        return True
    if not lic:
        return False
    m = FREE_PAT.search(lic.replace("CC BY", "CC BY"))
    if not m:
        return False
    # "CC BY-SA 4.0" / "CC BY-NC" 之类带限制的不算
    if FLAG_PAT.search(lic):
        return False
    return True


# ---------------- commons ----------------
def _info_batch(titles, min_width, allow_all, n):
    """按文件标题批量取 imageinfo（不依赖 CirrusSearch，稳定）。"""
    out = []
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        params = {
            "action": "query", "format": "json", "formatversion": "2",
            "titles": "|".join(chunk), "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "2000",
        }
        url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
        try:
            data = json.loads(_get(url))
        except Exception as e:  # noqa
            print(f"[warn] commons imageinfo: {e}", file=sys.stderr)
            continue
        for p in (data.get("query") or {}).get("pages") or []:
            ii = (p.get("imageinfo") or [{}])[0]
            if not ii:
                continue
            meta = ii.get("extmetadata") or {}
            lic = _clean((meta.get("LicenseShortName") or {}).get("value", ""))
            if not _license_ok(lic, allow_all):
                continue
            w, h = ii.get("width") or 0, ii.get("height") or 0
            if w < min_width or (ii.get("mime") or "").startswith("image/svg"):
                continue
            out.append({
                "provider": "commons",
                "title": p.get("title", "").replace("File:", ""),
                "author": _clean((meta.get("Artist") or {}).get("value", "")),
                "license": lic,
                "width": w, "height": h,
                "url": ii.get("url"),
                "thumb": ii.get("thumburl") or ii.get("url"),
                "page": ii.get("descriptionurl") or ("https://commons.wikimedia.org/wiki/" + urllib.parse.quote(p.get("title", ""))),
                "desc": _clean((meta.get("ImageDescription") or {}).get("value", ""))[:160],
            })
            if len(out) >= n:
                return out
    return out[:n]


def search_commons(q, n, min_width, allow_all, category=None):
    """优先 REST 搜索（不被 CirrusSearch 限流）；失败回退 action=query 搜索；--category 按分类列。"""
    titles = []
    if category:
        params = {
            "action": "query", "format": "json", "formatversion": "2",
            "generator": "categorymembers", "gcmtitle": "Category:" + category,
            "gcmtype": "file", "gcmlimit": str(min(max(n * 4, 20), 100)),
        }
        data = json.loads(_get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)))
        titles = [p["title"] for p in (data.get("query", {}).get("pages") or [])]
        return _info_batch(titles, min_width, allow_all, n)
    try:
        purl = "https://commons.wikimedia.org/w/rest.php/v1/search/page?" + urllib.parse.urlencode({"q": q, "limit": str(min(max(n * 4, 16), 50))})
        data = json.loads(_get(purl))
        for p in data.get("pages", []):
            t = p.get("title", "")
            if t.startswith("File:"):
                titles.append(t)
    except Exception as e:  # noqa
        print(f"[warn] commons rest search: {e}", file=sys.stderr)
    if len(titles) < 4:
        # 回退：全文搜索（可能被限流，重试 3 次）
        for attempt in range(3):
            params = {
                "action": "query", "format": "json", "formatversion": "2",
                "generator": "search", "gsrnamespace": "6", "gsrsearch": f"filetype:bitmap {q}",
                "gsrlimit": str(min(max(n * 3, 12), 50)),
                "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "2000",
            }
            try:
                data = json.loads(_get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)))
            except Exception as e:  # noqa
                print(f"[warn] commons search: {e}", file=sys.stderr)
                break
            if data.get("error"):
                time.sleep(2.0 * (attempt + 1))
                continue
            for p in data.get("query", {}).get("pages") or []:
                t = p.get("title", "")
                if t not in titles:
                    titles.append(t)
            break
    return _info_batch(titles, min_width, allow_all, n)


# ---------------- keyed providers ----------------
def search_pexels(q, n, min_width, allow_all):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return None
    url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(q)}&per_page={min(n, 30)}&orientation=landscape"
    data = json.loads(_get(url, headers={"Authorization": key}))
    out = []
    for p in data.get("photos", []):
        if (p.get("width") or 0) < min_width:
            continue
        out.append({
            "provider": "pexels", "title": (p.get("alt") or "")[:120], "author": p.get("photographer", ""),
            "license": "Pexels License (free commercial use, no redistribution as stock)",
            "width": p.get("width"), "height": p.get("height"),
            "url": p.get("src", {}).get("original"), "thumb": p.get("src", {}).get("large2x") or p.get("src", {}).get("large"),
            "page": p.get("url"), "desc": "",
        })
    return out[:n]


def search_pixabay(q, n, min_width, allow_all):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return None
    url = ("https://pixabay.com/api/?key=" + key + "&q=" + urllib.parse.quote(q) +
           f"&image_type=photo&safesearch=true&per_page={min(n * 2, 50)}&min_width={min_width}")
    data = json.loads(_get(url))
    out = []
    for p in data.get("hits", []):
        out.append({
            "provider": "pixabay", "title": (p.get("tags") or "")[:120], "author": p.get("user", ""),
            "license": "Pixabay Content License (free commercial use, no redistribution as stock)",
            "width": p.get("imageWidth"), "height": p.get("imageHeight"),
            "url": p.get("largeImageURL"), "thumb": p.get("webformatURL"),
            "page": p.get("pageURL"), "desc": "",
        })
    return out[:n]


def search_unsplash(q, n, min_width, allow_all):
    key = os.environ.get("UNSPLASH_ACCESS_KEY")
    if not key:
        return None
    url = ("https://api.unsplash.com/search/photos?query=" + urllib.parse.quote(q) +
           f"&per_page={min(n, 30)}&orientation=landscape&content_filter=high")
    data = json.loads(_get(url, headers={"Authorization": "Client-ID " + key}))
    out = []
    for p in data.get("results", []):
        if (p.get("width") or 0) < min_width:
            continue
        out.append({
            "provider": "unsplash", "title": (p.get("alt_description") or p.get("description") or "")[:120],
            "author": (p.get("user") or {}).get("name", ""),
            "license": "Unsplash License (free commercial use, no redistribution as stock)",
            "width": p.get("width"), "height": p.get("height"),
            "url": p.get("urls", {}).get("full"), "thumb": p.get("urls", {}).get("regular"),
            "page": p.get("links", {}).get("html"), "desc": "",
        })
    return out[:n]


# ---------------- download & credits ----------------
def _slug(s, n=48):
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", s).strip("-").lower()
    return s[:n] or "photo"


def download(results, out_dir, limit):
    os.makedirs(out_dir, exist_ok=True)
    saved = []
    for i, r in enumerate(results[:limit]):
        src = r.get("thumb") or r.get("url")
        if not src:
            continue
        ext = os.path.splitext(urllib.parse.urlparse(src).path)[1].lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            ext = ".jpg"
        fn = f"{i+1:02d}-{_slug(r.get('title') or r.get('provider') or 'photo')}{ext}"
        dst = os.path.join(out_dir, fn)
        try:
            blob = _get(src, timeout=60)
            with open(dst, "wb") as f:
                f.write(blob)
        except Exception as e:  # noqa
            print(f"  ! 下载失败 {r.get('title','')[:40]}: {e}", file=sys.stderr)
            continue
        r = dict(r, file=dst, bytes=len(blob))
        saved.append(r)
        print(f"  ✓ {dst}  {len(blob)//1024}KB  [{r['license'][:28]}]  {r['author'][:28]}")
    # 登记
    man_path = os.path.join(out_dir, "photo-manifest.json")
    old = []
    if os.path.exists(man_path):
        try:
            old = json.load(open(man_path, encoding="utf-8"))
        except Exception:  # noqa
            old = []
    old.extend(saved)
    json.dump(old, open(man_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cr = os.path.join(out_dir, "CREDITS-photos.md")
    with open(cr, "w", encoding="utf-8") as f:
        f.write("# 实拍照片来源与许可（photo_search.py 生成）\n\n")
        f.write("| 文件 | 标题 | 作者 | 许可 | 来源页 |\n|---|---|---|---|---|\n")
        for r in old:
            t = (r.get("title") or "").replace("|", "/")[:60]
            a = (r.get("author") or "").replace("|", "/")[:40] or "—"
            f.write(f"| `{os.path.basename(r.get('file',''))}` | {t} | {a} | {r.get('license','')} | {r.get('page','')} |\n")
        f.write("\n> CC BY 需在片尾/简介署名「作者 / 许可 / 来源」；CC0 与 Public Domain 不强制但建议署名。\n")
    print(f"\n登记：{man_path} / {cr}")
    return saved


EXAMPLES = [
    "hospital corridor night", "hospital ward room", "nurse station hospital", "doctor white coat back",
    "hospital window sunrise", "smartphone bed night dark", "playing cards fan dark", "credit card gold dark",
    "city dawn skyline window", "oncology ward", "medical chart clipboard", "hand holding phone screen dark",
]


def main():
    ap = argparse.ArgumentParser(description="实拍优先：找可用的真实照片（默认维基共享资源，免 key）")
    ap.add_argument("query", nargs="?", help="检索词（英文效果最好；也支持中文）")
    ap.add_argument("-n", "--num", type=int, default=10)
    ap.add_argument("--provider", default="commons", choices=["commons", "pexels", "pixabay", "unsplash", "auto"])
    ap.add_argument("--category", default="", help="Commons 分类名（如 'Hospital corridors'），比关键词更准")
    ap.add_argument("--license", default="free", choices=["free", "all"], help="free=CC0/PD/CC BY；all=含 BY-SA/NC/ND（仅参考）")
    ap.add_argument("--min-width", type=int, default=1600)
    ap.add_argument("--out", default="", help="下载目录（给了才会下载）")
    ap.add_argument("--download", type=int, default=0, help="下载前 K 张")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--example", action="store_true")
    a = ap.parse_args()

    if a.example or not a.query:
        print("常用检索式（英文）：")
        for e in EXAMPLES:
            print("  -", e)
        return

    allow_all = a.license == "all"
    providers = [a.provider] if a.provider != "auto" else ["commons", "pexels", "pixabay", "unsplash"]
    fn = {"commons": search_commons, "pexels": search_pexels, "pixabay": search_pixabay, "unsplash": search_unsplash}
    results, used = [], []
    for p in providers:
        if p in PROVIDER_KEY and not os.environ.get(PROVIDER_KEY[p]):
            print(f"[skip] {p}: 未设 {PROVIDER_KEY[p]}", file=sys.stderr)
            continue
        try:
            if p == "commons":
                r = fn[p](a.query, a.num, a.min_width, allow_all, a.category or None)
            else:
                r = fn[p](a.query, a.num, a.min_width, allow_all)
        except Exception as e:  # noqa
            print(f"[warn] {p}: {e}", file=sys.stderr)
            continue
        if r:
            results += r
            used.append(p)
            if a.provider != "auto":
                break

    if not results:
        print("没搜到合规结果。建议：换更具体的英文词 / 降 --min-width / 用 --license all 看有没有 BY-SA 的合适图再联系作者。", file=sys.stderr)
        sys.exit(1)

    if a.json:
        print(json.dumps(results[:a.num], ensure_ascii=False, indent=1))
    else:
        print(f"# {a.query}  （{','.join(used)}，{len(results)} 条，许可过滤={'关' if allow_all else 'CC0/PD/CC BY'}）")
        for i, r in enumerate(results[:a.num]):
            print(f"[{i+1:02d}] {r['title'][:56]} | {r['width']}×{r['height']} | {r['license']} | {r['author'][:24]}")
            print(f"     {r['page']}")
            if r.get("desc"):
                print(f"     desc: {r['desc'][:100]}")
    if a.out and a.download:
        download(results, a.out, a.download)


if __name__ == "__main__":
    main()
