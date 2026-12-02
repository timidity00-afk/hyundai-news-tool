"""현대자동차그룹 뉴스(최근 며칠) + 그룹 인사 기사(최근 6개월)를 구글뉴스 RSS에서 모아 data.json으로 저장 (표준 라이브러리만 사용, 인증키 불필요)"""
import difflib, json, os, re, sys, time, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")

# ---- 필요하면 여기만 고치면 됨 ----
DAYS = 2  # '전체 뉴스' 탭: 최근 며칠 기사
# 검색은 한 번에 최대 100건이라 여러 묶음으로 나눠 검색해 합침
QUERIES = ["현대차그룹 OR 현대자동차그룹", "현대차 OR 현대자동차", "기아",
           "현대모비스 OR 현대제철 OR 현대글로비스 OR 현대로템 OR 현대위아 OR 현대오토에버 OR 현대건설"]
EXCLUDE = ["타이거즈", "KBO", "프로야구", "배구", "프로농구", "V리그", "KBL"]  # 제목에 있으면 제외(스포츠 기사 등)
TAGS = [("현대자동차그룹", "그룹"), ("현대차그룹", "그룹"), ("현대모비스", "모비스"), ("현대제철", "제철"),
        ("현대글로비스", "글로비스"), ("현대로템", "로템"), ("현대위아", "위아"), ("현대오토에버", "오토에버"),
        ("현대건설", "건설"), ("기아", "기아"), ("현대자동차", "현대차"), ("현대차", "현대차")]
# '그룹 인사' 탭: 최근 며칠(HR_DAYS) 기사. 회사별로 따로 검색하고, 제목에 인사 관련 단어가 있는 기사만 남김
HR_DAYS = 180
HR_COMPANIES = ["현대차그룹", "현대자동차그룹", "현대차", "기아", "현대모비스", "현대제철", "현대글로비스", "현대로템",
                "현대위아", "현대오토에버", "현대건설"]
HR_QUERIES = [c + " 인사 OR 승진 OR 선임 OR 신임 OR 영입" for c in HR_COMPANIES]
HR_WORDS = ["인사", "승진", "선임", "신임", "영입", "부회장", "부사장", "사장", "전무", "상무", "대표이사", "임원",
            "조직개편", "퇴임", "사임", "발탁", "내정"]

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

def fetch(query, datefmt="%m.%d %H:%M"):
    """구글뉴스 RSS 1회 호출 -> ([(시각, 기사)], 받은 전체 건수)"""
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    out, n = [], 0
    for it in ET.fromstring(get(url)).iter("item"):
        n += 1
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        if not norm(title) or any(w in title for w in EXCLUDE):
            continue
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate")).astimezone(KST)
        except Exception:
            dt = NOW
        out.append((dt, {"title": title, "source": src, "tag": tag_of(title), "date": dt.strftime(datefmt),
                         "ts": dt.isoformat(), "url": it.findtext("link")}))
    return out, n

def dedupe(raw):
    """(시각, 기사) 목록에서 같은 기사를 하나만 남김. 최신순으로 정렬해 돌려줌"""
    raw = sorted(raw, key=lambda x: x[0], reverse=True)
    kept, keys, links = [], [], set()
    for _, a in raw:
        k = norm(a["title"])
        if a["url"] in links:
            continue
        # 같은 회사 기사끼리는 제목이 80% 이상 비슷하면 중복, 다른 회사 기사는 92% 이상일 때만 중복
        if any(similar(k, o, 0.8 if a["tag"] == t else 0.92) for o, t in keys):
            continue
        links.add(a["url"]); keys.append((k, a["tag"])); kept.append(a)
    return kept

def collect():
    raw, fails = [], []
    for q in QUERIES:
        try:
            raw += fetch(q + f" when:{DAYS}d")[0]
        except Exception as e:
            fails.append(str(e)[:100])
    if not raw and fails:
        raise RuntimeError(" | ".join(fails))
    return dedupe(raw), fails

def window_fetch(q, a, b):
    """a~b 날짜(양 끝 포함) 구간 검색. 100건 가까이 나오면 구간을 반으로 나눠 다시 검색"""
    items, n = fetch(f"{q} after:{a:%Y-%m-%d} before:{b + timedelta(days=1):%Y-%m-%d}", "%Y.%m.%d")
    time.sleep(0.4)
    if n >= 95 and (b - a).days >= 1:
        mid = a + (b - a) // 2
        return window_fetch(q, a, mid) + window_fetch(q, mid + timedelta(days=1), b)
    return items

def hr_collect(full, old):
    today, cutoff = NOW.date(), NOW.date() - timedelta(days=HR_DAYS)
    spans = [(today - timedelta(days=3), today)]  # 평소에는 최근 3일만
    if full:  # 하루 첫 수집 때는 6개월 전체를 30일 단위로 다시 훑음
        spans, end = [], today
        while end >= cutoff:
            start = max(end - timedelta(days=29), cutoff)
            spans.append((start, end)); end = start - timedelta(days=1)
    raw, fails = [], 0
    for q in HR_QUERIES:
        for a, b in spans:
            try:
                raw += window_fetch(q, a, b)
            except Exception:
                fails += 1
    if not raw and fails:
        raise RuntimeError(f"검색 {fails}건 모두 실패")
    raw = [(dt, a) for dt, a in raw if a["tag"] and any(w in a["title"].replace("인사이트", "") for w in HR_WORDS)]  # "인사이트"는 인사 기사가 아님
    for a in old:  # 이전에 모아 둔 기사와 합침
        try:
            raw.append((datetime.fromisoformat(a["ts"]), a))
        except Exception:
            pass
    raw = [(dt, a) for dt, a in raw if dt.date() >= cutoff]
    return dedupe(raw), fails

def main():
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        old = {}
    stamp = NOW.strftime("%Y-%m-%d %H:%M")
    data = {"items": old.get("items", []), "days": DAYS, "hr": old.get("hr", []), "hr_days": HR_DAYS,
            "hr_updated": old.get("hr_updated", ""), "hr_full": old.get("hr_full", ""),
            "notes": [], "sample": old.get("sample", False)}
    try:
        data["items"], fails = collect(); data["sample"] = False
        if fails:
            data["notes"].append(f"뉴스 검색 {len(fails)}건 일시 실패(나머지는 정상 수집)")
    except Exception as e:
        print("뉴스 수집 실패:", e, file=sys.stderr)
        data["notes"].append("뉴스 갱신 실패(이전 내용 표시): " + str(e)[:200])
    try:
        today = NOW.strftime("%Y-%m-%d")
        full = (not data["hr"]) or data["hr_full"] != today
        data["hr"], fails = hr_collect(full, data["hr"]); data["hr_updated"] = stamp
        if full and not fails:
            data["hr_full"] = today  # 전체 검색이 오류 없이 끝나야 '오늘 완료'로 기록
        if fails:
            data["notes"].append(f"인사 검색 {fails}건 일시 실패(다음 수집 때 다시 시도)")
    except Exception as e:
        print("인사 수집 실패:", e, file=sys.stderr)
        data["notes"].append("인사 갱신 실패(이전 내용 표시): " + str(e)[:200])
    data["updated"] = stamp
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
