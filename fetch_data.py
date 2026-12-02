"""현대자동차그룹 뉴스를 구글뉴스 RSS에서 모아 data.json으로 저장 (표준 라이브러리만 사용, 인증키 불필요)"""
import difflib, json, os, re, sys, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")

# ---- 필요하면 여기만 고치면 됨 ----
DAYS = 2  # 최근 며칠 기사
# 검색은 한 번에 최대 100건이라 여러 묶음으로 나눠 검색해 합침
QUERIES = ["현대차그룹 OR 현대자동차그룹", "현대차 OR 현대자동차", "기아",
           "현대모비스 OR 현대제철 OR 현대글로비스 OR 현대로템 OR 현대위아 OR 현대오토에버 OR 현대건설"]
EXCLUDE = ["타이거즈", "KBO", "프로야구", "배구", "프로농구", "V리그", "KBL"]  # 제목에 있으면 제외(스포츠 기사 등)
TAGS = [("현대자동차그룹", "그룹"), ("현대차그룹", "그룹"), ("현대모비스", "모비스"), ("현대제철", "제철"),
        ("현대글로비스", "글로비스"), ("현대로템", "로템"), ("현대위아", "위아"), ("현대오토에버", "오토에버"),
        ("현대건설", "건설"), ("기아", "기아"), ("현대자동차", "현대차"), ("현대차", "현대차")]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()

def norm(t):
    return re.sub(r"[^0-9a-z가-힣]", "", t.lower())

def tag_of(title):
    pos = [(title.find(k), i, t) for i, (k, t) in enumerate(TAGS) if k in title]
    return min(pos)[2] if pos else ""

def similar(a, b, thr):
    sm = difflib.SequenceMatcher(None, a, b)
    return sm.real_quick_ratio() >= thr and sm.quick_ratio() >= thr and sm.ratio() >= thr

def fetch(q):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q + f" when:{DAYS}d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    out = []
    for it in ET.fromstring(get(url)).iter("item"):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        if not norm(title) or any(w in title for w in EXCLUDE):
            continue
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate")).astimezone(KST)
        except Exception:
            dt = None
        out.append((dt or NOW, {"title": title, "source": src, "tag": tag_of(title),
                                "date": dt.strftime("%m.%d %H:%M") if dt else "", "url": it.findtext("link")}))
    return out

def collect():
    raw, fails = [], []
    for q in QUERIES:
        try:
            raw += fetch(q)
        except Exception as e:
            fails.append(str(e)[:100])
    if not raw and fails:
        raise RuntimeError(" | ".join(fails))
    raw.sort(key=lambda x: x[0], reverse=True)
    kept, keys, links = [], [], set()
    for _, a in raw:  # 최신순으로 훑으며 같은 기사는 하나만 남김
        k = norm(a["title"])
        if a["url"] in links:
            continue
        # 같은 회사 기사끼리는 제목이 80% 이상 비슷하면 중복, 다른 회사 기사는 92% 이상일 때만 중복
        if any(similar(k, o, 0.8 if a["tag"] == t else 0.92) for o, t in keys):
            continue
        links.add(a["url"]); keys.append((k, a["tag"])); kept.append(a)
    return kept, fails

def main():
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        old = {}
    stamp = NOW.strftime("%Y-%m-%d %H:%M")
    data = {"items": old.get("items", []), "days": DAYS, "notes": [], "sample": old.get("sample", False)}
    try:
        data["items"], fails = collect(); data["sample"] = False
        if fails:
            data["notes"].append(f"검색 {len(fails)}건 일시 실패(나머지는 정상 수집)")
    except Exception as e:
        print("수집 실패:", e, file=sys.stderr)
        data["notes"].append("갱신 실패(이전 내용 표시): " + str(e)[:200])
    data["updated"] = stamp
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
