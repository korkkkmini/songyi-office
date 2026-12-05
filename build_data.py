#!/usr/bin/env python3
"""송이 오피스 data.json 생성기.

공개 대시보드용 요약만 만든다.
  · 집계 기준: 12월 실전(2026-11-30~)만 기본 화면에 올린다.
  · 11월 프리시즌 테스트는 정산실 접힌 토글용으로만 남긴다.
  · 전략 원리·수집 출처·계산 기준 같은 내부 정보는 싣지 않는다(추상적 상태 문구만).
"""
import csv, json, collections, datetime, os, re

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(BASE, ".."))
WS = os.path.normpath(os.path.join(BASE, "../../.."))
KST = datetime.timezone(datetime.timedelta(hours=9))

SEASON_START = "2026-11-30"      # 이 날 이후 구매분 = 12월 실전
GOAL_TARGET = 1_000_000
BASE_BALANCE_1130 = 100030       # 11/30 10만 원 충전 직후 실확인 잔액

# ─────────────────────────────────────────── 장부
rows = list(csv.DictReader(open(os.path.join(DATA, "pickle_purchase_ledger.csv"), encoding="utf-8-sig")))
mine = [r for r in rows if "직접 구매" not in (r.get("notes") or "")]      # 송이 단독 집행분
settled = [r for r in mine if r["status"] in ("적중", "미적중")]
unsettled = [r for r in mine if r["status"] not in ("적중", "미적중")]

dec_settled = [r for r in settled if (r["purchase_date"] or "") >= SEASON_START]
nov_settled = [r for r in settled if (r["purchase_date"] or "") < SEASON_START]
dec_bets = [r for r in mine if (r["purchase_date"] or "") >= SEASON_START]

def num(v):
    return f"{int(round(float(v))):,}"

def won(v, sign=True):
    v = int(round(float(v)))
    if v == 0:
        return "0원"
    if not sign:
        return f"{abs(v):,}원"
    return ("+" if v > 0 else "−") + f"{abs(v):,}원"

def agg(rs):
    stake = sum(float(r["bet_amount"]) for r in rs)
    ret = sum(float(r["actual_payout"] or 0) for r in rs)
    w = sum(1 for r in rs if r["status"] == "적중")
    n = len(rs)
    pl = ret - stake
    return {
        "n": n, "w": w, "l": n - w,
        "win_rate": round(w / n * 100, 1) if n else 0.0,
        "stake": stake, "ret": ret, "profit": pl,
        "roi": round(pl / stake * 100, 1) if stake else 0.0,
    }

season = agg(dec_settled)
nov = agg(nov_settled)

# 2026-12-02 장부 개편: 11월 개별 행은 메인 장부에서 제거했으므로 요약 JSON만 참조한다.
if not nov_settled:
    try:
        _novj = json.load(open(os.path.join(DATA, "11월_테스트기간_요약.json"), encoding="utf-8"))
        _s = _novj["settled"]
        nov = {
            "n": int(_s["n"]), "w": int(_s["w"]), "l": int(_s["l"]),
            "win_rate": round(_s["w"] / _s["n"] * 100, 1) if _s["n"] else 0.0,
            "stake": float(_s["stake"]), "ret": float(_s["ret"]),
            "profit": float(_s["profit"]), "roi": float(_s["roi"]),
        }
    except Exception as _e:
        print("WARN: 11월 요약 로드 실패", _e)

# 예치금 — 실전 시작 잔액에서 시즌 집행액을 빼고 적중금을 더한다.
SEASON_STAKED = sum(float(r["bet_amount"]) for r in dec_bets)
SEASON_RETURNED = sum(float(r["actual_payout"] or 0) for r in dec_settled)
BALANCE = int(round(BASE_BALANCE_1130 - SEASON_STAKED + SEASON_RETURNED))
pending_stake = sum(float(r["bet_amount"]) for r in unsettled)

# ─────────────────────────────────────────── 정산 내역 라벨
SPORT = {
    "EA08-B9A0-D621-DAE0": "축구", "8A08-BEA2-7739-D1D0": "축구", "8A08-E661-7739-D430": "농구",
    "BA18-E321-D719-D300": "축구", "8208-E3A2-3671-DF50": "축구", "9209-8258-F601-D600": "농구",
    "9A11-BD65-D761-D4B0": "축구", "EA09-BD46-3709-DC50": "축구", "EA11-DF3C-7719-D990": "농구",
    "E209-DE5C-D641-D210": "농구", "CA02-0B99-5659-DA20": "농구", "E202-0C7A-7649-D7A0": "혼합",
    "F212-81D4-7769-D440": "농구", "EA1A-8DD3-9701-D330": "농구",
    "CA12-EEB1-D769-DE60": "농구", "CA1A-EEB1-D769-D0C0": "축구",
    "C203-36CE-1751-D8D0": "농구", "E21B-8664-7641-D5C0": "농구",
    "F213-D6B4-5909-DCF0": "농구",
}

LABEL = {
    "EA08-B9A0-D621-DAE0": ("138회차", "4폴더 · 축구 2경기 적중", "@12.3"),
    "8A08-BEA2-7739-D1D0": ("138회차", "4폴더 · 축구 2경기 적중", "@9.1"),
    "8A08-E661-7739-D430": ("139회차", "WKBL 언더 139.5", "@1.74"),
    "BA18-E321-D719-D300": ("139회차", "브렌트퍼드 H-1.0 패", "@1.54"),
    "8208-E3A2-3671-DF50": ("139회차", "레반테 H-1.0 패", "@1.61"),
    "9209-8258-F601-D600": ("140회차", "NBA 언더 214.5", "@1.75"),
    "9A11-BD65-D761-D4B0": ("140회차", "브뤼허 H+1.0", "@2.20"),
    "EA09-BD46-3709-DC50": ("140회차", "릴 H+1.0", "@2.25"),
    "EA11-DF3C-7719-D990": ("140회차", "NBA 언더 224.5", "@1.72"),
    "E209-DE5C-D641-D210": ("140회차", "2폴 · NBA", "@3.01"),
    "CA02-0B99-5659-DA20": ("140회차", "카타르–한국 농구 승", "@2.20"),
    "E202-0C7A-7649-D7A0": ("140회차", "4폴더 · 농구+축구", "@23.0"),
    "F212-81D4-7769-D440": ("141회차", "NBA 언더 228.5", "@1.76"),
    "EA1A-8DD3-9701-D330": ("141회차", "NBA 언더 218.5", "@1.76"),
    "CA12-EEB1-D769-DE60": ("141회차", "WKBL 핸디 -1.5", "@1.68"),
    "CA1A-EEB1-D769-D0C0": ("141회차", "K리그1 인천–강원 오버 2.5", "@2.18"),
    "EA1B-0184-B639-D500": ("141회차", "2폴 · 아코루냐 U3.5 + 클리블랜드 H-1.5", "@3.64"),
    "B213-0584-F731-DB10": ("141회차", "2폴 · 카타르 H+19.5 + 오세르 U2.5", "@3.75"),
    "CA1B-03E5-5659-D030": ("141회차", "2폴 · 레바논–중국 + 툴루즈 O2.5", "@4.03"),
    "C203-36CE-1751-D8D0": ("142회차", "새크라멘토–미네소타 · 언더 220.5", "@1.77"),
    "E21B-8664-7641-D5C0": ("142회차", "2폴 · 휴스턴 U223.5 + 밀워키 O226.5", "@3.06"),
    "F213-D6B4-5909-DCF0": ("143회차", "2폴 · 필라 76s U228.5 + 휴스턴 U217.5", "@3.00"),
}

def label_of(r):
    if r["ticket_no"] in LABEL:
        return LABEL[r["ticket_no"]]
    desc = re.sub(r"\s*@[\d.]+", "", r.get("picks_summary") or "").replace("_", " ")
    desc = re.sub(r"\s+", " ", desc).strip()
    try:
        odds = f"@{float(r['expected_odds']):.2f}"
    except Exception:
        odds = "-"
    return (f"{r['round_no']}회차", desc[:52], odds)

BASKET_WORDS = ("NBA", "WKBL", "KBL", "FIBA", "농구", "애틀랜타", "보스턴", "브루클린", "샬럿", "시카고",
                "클리블랜드", "댈러스", "덴버", "디트로이트", "골든스테이트", "GSW", "휴스턴", "인디애나", "클리퍼스",
                "레이커스", "멤피스", "마이애미", "밀워키", "미네소타", "뉴올리언스", "뉴욕", "OKC", "올랜도",
                "필라델피아", "피닉스", "포틀랜드", "새크라멘토", "샌안토니오", "토론토", "유타", "워싱턴", "매직")
VOLLEY_WORDS = ("배구", "V리그", "대한항공", "현대캐피탈", "삼성화재", "한국전력", "KB손해보험", "OK금융",
                "우리카드", "흥국생명", "현대건설", "정관장", "도로공사", "IBK", "페퍼", "GS칼텍스")


def sport_of(r):
    """티켓 종목 판정 — 명시 매핑 우선, 없으면 픽 요약의 팀·리그 키워드로 판정."""
    if r["ticket_no"] in SPORT:
        return SPORT[r["ticket_no"]]
    s = r.get("picks_summary") or ""
    if any(k in s for k in BASKET_WORDS):
        return "농구"
    if any(k in s for k in VOLLEY_WORDS):
        return "배구"
    return "축구"


def row(r):
    rnd, desc, odds = label_of(r)
    stake = float(r["bet_amount"])
    ret = float(r["actual_payout"] or 0)
    return {
        "date": r["purchase_date"][5:].replace("-", "/"),
        "round": rnd,
        "sport": sport_of(r),
        "desc": desc,
        "odds": odds,
        "stake": stake,
        "profit": ret - stake,
        "win": r["status"] == "적중",
    }

def recent_first(rs):
    order = {r["ticket_no"]: i for i, r in reversed(list(enumerate(rs)))}
    return [row(r) for r in sorted(rs, key=lambda x: (x["purchase_date"], order.get(x["ticket_no"], 0)), reverse=True)]

history_dec = recent_first(dec_settled)
history_nov = recent_first(nov_settled)

# 12월 실전 누적 손익 (휴게실 추이)
equity, cum = [], 0.0
for i, r in enumerate(sorted(dec_settled, key=lambda x: x["purchase_date"]), 1):
    rw = row(r)
    cum += rw["profit"]
    equity.append({"i": i, "date": rw["date"], "desc": rw["desc"],
                   "profit": rw["profit"], "cum": round(cum, 2)})

# ─────────────────────────────────────────── 감시 상태
radar_state = json.load(open(os.path.join(
    WS, "scheduled-actions/⚡-실시간-시차-갭-부상-레이더/state/radar.json"), encoding="utf-8"))
checked_at = radar_state.get("checked_at") or ""
live_markets = sum(1 for v in (radar_state.get("last_odds") or {}).values() if v)
open_markets = len(radar_state.get("last_odds") or {})

def brief_head():
    """브리핑 첫 줄에서 (마켓 수, 관측시각, 회차)를 읽는다. 없으면 (0, "", 0)."""
    path = os.path.join(DATA, "analysis", "실시간_전경기_자동브리핑.md")
    try:
        head = open(path, encoding="utf-8").readline()
    except OSError:
        return 0, "", 0
    m = re.search(r"(\d{2}:\d{2}) KST · (\d+)회차 발매중 (\d+)마켓", head)
    if not m:
        return 0, "", 0
    return int(m.group(3)), m.group(1), int(m.group(2))

BRIEF_N, BRIEF_AT, BRIEF_RND = brief_head()
# 2026-12-04 감사: 헤더 회차가 "143회차"로 하드코딩돼 있어 오늘(144회차) 화면에도 전 회차가 박혀 있었다.
#   브리핑 헤더 회차 → 장부 최신 회차 순으로 계산한다.
LEDGER_MAX_ROUND = max((int(r["round_no"]) for r in mine if str(r.get("round_no") or "").isdigit()), default=0)
CUR_ROUND = max(BRIEF_RND, LEDGER_MAX_ROUND) or 0
monitor_markets = BRIEF_N or live_markets or open_markets

now = datetime.datetime.now(KST).replace(microsecond=0)

# ─────────────────────────────────────────── 자동 실행 일정(공개 문구로 정리)
SKIP = ("에스디아이", "Muse", "muse", "explore", "my-day", "heartbeat", "아침 브리핑")
KIND = [
    ("레이더", "실시간 시장 감시", "📡"),
    ("감시", "실시간 시장 감시", "📡"),
    ("자동 누적", "회차 데이터 수집", "📥"),
    ("복기", "전날 경기 복기", "🔍"),
    ("리포트", "일일 성적 리포트", "📊"),
    ("충전", "예치금 점검", "💳"),
    ("기획", "월간 운용 계획", "📋"),
]

def clean_schedule_item(raw_title):
    for key, label, icon in KIND:
        if key in raw_title:
            return label, icon
    return re.sub(r"[^\w가-힣\s·\-]", "", raw_title).strip() or "자동 작업", "⚙️"

def cycle_text(fm):
    m_int = re.search(r"every:\s*'?(\d+[mh])", fm)
    times = list(dict.fromkeys(re.findall(r"at:\s*'?\"?(\d{2}:\d{2})", fm)))
    if "interval" in fm and m_int:
        return m_int.group(1).replace("m", "분").replace("h", "시간") + "마다"
    if times:
        # 2026-12-04: 주간(weekly) 스케줄의 요일 묶음을 사람이 읽는 문장으로 — 종전에는
        #   `매일 18:00 · 13:00 · 15:00 · 18:00` 처럼 같은 시각이 중복돼 보였다.
        days = None
        try:
            import yaml
            head = fm.strip()
            parsed = yaml.safe_load(head) or {}
            sched = parsed.get("schedule") if isinstance(parsed, dict) else None
            if isinstance(sched, list) and any(isinstance(x, dict) and x.get("weekday") for x in sched):
                week = {"mon", "tue", "wed", "thu", "fri"}
                end = {"sat", "sun"}
                groups = []
                for item in sched:
                    if not isinstance(item, dict):
                        continue
                    wd = item.get("weekday")
                    wd = wd if isinstance(wd, list) else ([wd] if wd else [])
                    wd = {str(x).strip()[:3].lower() for x in wd}
                    at = str(item.get("at") or "").strip()
                    if not at:
                        continue
                    if wd == week:
                        tag = "평일"
                    elif wd == end:
                        tag = "주말"
                    elif wd >= {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}:
                        tag = "매일"
                    else:
                        tag = "요일별"
                    if groups and groups[-1][0] == tag:
                        if at not in groups[-1][1]:
                            groups[-1][1].append(at)
                    else:
                        groups.append((tag, [at]))
                if groups:
                    days = " · ".join(f"{tag} {' · '.join(ats)}" for tag, ats in groups)
        except Exception:
            days = None
        if days:
            return days
        return "매일 " + " · ".join(times)
    return "정기"

def load_schedule():
    items, root = [], os.path.join(WS, "scheduled-actions")
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return items
    for n in names:
        p = os.path.join(root, n)
        ap, mp = os.path.join(p, "action.md"), os.path.join(p, "meta.json")
        if not (os.path.isdir(p) and os.path.exists(ap) and os.path.exists(mp)):
            continue
        try:
            txt = open(ap, encoding="utf-8").read()
            meta = json.load(open(mp, encoding="utf-8"))
        except Exception:
            continue
        if "paused: true" in txt or not meta.get("next_run_at"):
            continue
        if meta.get("state") in ("paused", "completed", "draft"):
            continue
        title = n
        fm = ""
        if txt.startswith("---"):
            parts = txt.split("---", 2)
            if len(parts) >= 3:
                fm = parts[1]
        for line in (fm or txt).splitlines():
            if line.startswith("title:"):
                title = line.split(":", 1)[1].strip().strip('"').strip("'")
                break
        if any(k in title for k in SKIP):
            continue
        name, icon = clean_schedule_item(title)
        items.append({"icon": icon, "name": name, "cycle": cycle_text(fm),
                      "next": meta.get("next_run_at") or ""})
    items.sort(key=lambda x: x["next"])
    return items[:6]

# ─────────────────────────────────────────── 최근 확정 내역 하이라이트 (적중·미적중 모두)
highlights = []
for r in sorted(dec_settled, key=lambda x: x["purchase_date"], reverse=True)[:3]:
    rw = row(r)
    highlights.append({"date": rw["date"], "sport": rw["sport"],
                       "kind": "단폴" if int(r["folders"] or 1) == 1 else f"{int(r['folders'])}폴",
                       "odds": rw["odds"], "profit": rw["profit"], "win": rw["win"]})

# 12월 단폴/다폴·종목 요약
by_folder = collections.defaultdict(list)
for r in dec_settled:
    by_folder["단폴" if int(r["folders"] or 1) == 1 else "다폴"].append(r)
by_sport = collections.defaultdict(list)
for r in dec_settled:
    by_sport[row(r)["sport"]].append(r)
folder_rows = [dict(name=k, **agg(v)) for k, v in by_folder.items()]
sport_rows = [dict(name=k, **agg(v)) for k, v in by_sport.items()]

latest = history_dec[0] if history_dec else None


# ─────────────────────────────────────────── 휴게실 '송이의 한마디' (2026-12-04 동적 생성)
#   종전에는 12/02 2폴 복기 문구가 하드코딩돼 장부가 바뀌어도 그대로 남았다.
#   이제 최근 정산 1건·누적 성적·대기 건수·현재 날짜만으로 매 빌드 새로 쓴다(없는 사실은 만들지 않는다).
def lounge_message() -> list:
    body = []
    if season["n"]:
        body.append(f"{now.month}월 {now.day}일 기준, 12월 실전 {season['n']}전 {season['w']}승 {season['l']}패"
                    f" · 순수익 {won(season['profit'])} (ROI {season['roi']:+.1f}%)이에요.")
    else:
        body.append(f"{now.month}월 {now.day}일 기준, 12월 실전은 아직 정산된 티켓이 없어요.")
    if latest:
        result = "적중" if latest["win"] else "미적중"
        body.append(f"최근 정산은 {latest['date']} {latest['round']} '{latest['desc']}' {latest['odds']}"
                    f" — {result}, 순수익 {won(latest['profit'])}이에요.")
    if unsettled:
        body.append(f"지금 정산 대기 {len(unsettled)}건 · 집행 {num(pending_stake)}원이 남아 있어요."
                    f" 결과가 확정되면 장부와 이 화면에 바로 반영합니다.")
    else:
        body.append("지금은 정산 대기 티켓이 없어요. 다음 구매도 검증 기준을 통과한 자리에서만 집행합니다.")
    body.append("매일 13시에 성적과 다음 계획을 정리해 올리고, 이 오피스는 자동으로 최신 상태로 갱신돼요.")
    return body

# ───────────────────────────────── EV 구간별 실측 표 (2026-12-05 신설)
#   `analysis/candidate_decisions.csv` 의 **채점된 행**(result/hit 있음 · 시장 선택 있음)을
#   true_ev 구간으로 묵어 n · 적중률 · 평균배당 · ROI 를 낸다. 12/05 EV ★0.96·소액 0.93~0.96
#   기준을 화면에서 바로 검증할 수 있게 하려는 것이며, 표본이 작은 구간은 그대로 작게 보여 준다.
EV_BANDS = [(0.00, 0.93, "0.93 미만"), (0.93, 0.95, "0.93~0.95"), (0.95, 0.96, "0.95~0.96"),
            (0.96, 0.98, "0.96~0.98 ★"), (0.98, 1.00, "0.98~1.00"),
            (1.00, 1.02, "1.00~1.02"), (1.02, 9.99, "1.02 이상")]


def ev_band_table():
    path = os.path.join(DATA, "analysis", "candidate_decisions.csv")
    if not os.path.exists(path):
        return [], {"n": 0, "rounds": ""}
    graded, rounds = [], set()
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if (r.get("hit") or "") not in ("적중", "미적중", "적특"):
            continue
        if (r.get("market") or "") in ("", "(전체)"):
            continue
        try:
            ev = float(r.get("true_ev") or "")
            od = float(r.get("bm_odds") or "") if r.get("bm_odds") else None
        except ValueError:
            continue
        graded.append((ev, od, 1 if r["hit"] == "적중" else 0, r.get("round") or ""))
        if r.get("round"):
            rounds.add(str(r["round"]))
    out = []
    for lo, hi, label in EV_BANDS:
        sel = [g for g in graded if lo <= g[0] < hi]
        if not sel:
            out.append({"band": label, "n": 0, "hit_rate": None, "avg_odds": None, "roi": None})
            continue
        n = len(sel)
        wins = sum(g[2] for g in sel)
        priced = [(g[1], g[2]) for g in sel if g[1]]
        roi = None
        if priced:
            # 배당이 기록된 행만으로 ROI(이기면 배당만큼, 지면 0). 배당없는 행은 분모에서 뺀다.
            roi = round((sum(o * h for o, h in priced) / len(priced) - 1) * 100, 1)
        out.append({"band": label, "n": n, "hit_rate": round(wins / n * 100, 1),
                    "avg_odds": round(sum(o for o, _ in priced) / len(priced), 2) if priced else None,
                    "priced": len(priced), "roi": roi})
    meta = {"n": len(graded), "rounds": ",".join(sorted(rounds, key=lambda x: int(x) if x.isdigit() else 999))}
    return out, meta


EV_BANDS_ROWS, EV_BANDS_META = ev_band_table()

ANALYSIS_RULES = [
    "본선 ★ = 실질 EV ≥ 0.96 (라인갭 1.5점+·결장 확인 자리는 0.95)",
    "소액 트랙 = EV 0.93~0.96 · 단폴 3~5천 원 · 1일 2~3건",
    "배당 1.40 하한 · 홀짝(SUM) 제외 · 4폴은 요청 시",
    "KBL · V리그 Pinnacle 자동 대조 / MLS · A리그 ESPN 보완",
    "3면 핸디는 1X2 역산 푸아송 (EV 1.00+ ★, 0.93~1.00 관찰)",
    "국내 선발·라인업 파서 반영 (KBL · WKBL · V리그)",
]

data = {
    "meta": {
        "generated_at": now.isoformat(),
        "generated_label": now.strftime("%m월 %d일 %H:%M"),
        "office": "송이 프로토 본부",
        "round": f"{CUR_ROUND}회차" if CUR_ROUND else "-",
        "level": "Lv.3 송이",
        "parts": 4,
        "balance": BALANCE,
        "season_start": SEASON_START,
    },
    "command": {
        "title": "지휘실",
        "subtitle": "12월 실전 운용 현황",
        "season": season,
        "goal": {"target": GOAL_TARGET, "current": season["profit"],
                 "pct": round(season["profit"] / GOAL_TARGET * 100, 1)},
        "balance": BALANCE,
        "pending": {
            "n": len(unsettled),
            "stake": pending_stake,
            "items": [
                {
                    "round": label_of(r)[0],
                    "desc": label_of(r)[1],
                    "odds": label_of(r)[2],
                    "stake": float(r["bet_amount"]),
                    "exp": float(r["expected_payout"] or round(float(r["bet_amount"]) * float(r["total_odds"] or 1))),
                }
                for r in reversed(unsettled)
            ],
        },
        "latest": latest,
        "folder": folder_rows,
        "sport": sport_rows,
    },
    "radar": {
        "title": "레이더실",
        "subtitle": "실시간 시장 감시",
        "updated": checked_at[11:16] if checked_at else "—",
        "kpis": [
            {"label": "감시 마켓", "value": f"{monitor_markets}", "unit": "개"},
            {"label": "최근 체크", "value": checked_at[11:16] if checked_at else "—", "unit": "KST"},
            {"label": "감시 상태", "value": "정상", "unit": "가동 중"},
        ],
        "status": [
            {"title": "실시간 시황 분석 중", "desc": "해외·국내 배당 흐름을 5분마다 확인(야간 15분)", "state": "가동 중"},
            {"title": "해외-국내 시차 분석", "desc": "시장 반응 차이를 정밀 비교", "state": "가동 중"},
            {"title": "AI 정밀 검증", "desc": "기준을 통과한 자리만 집행 대상", "state": "정상"},
        ],
        "highlights": highlights,
    },
    "analysis": {
        "title": "데이터 분석실",
        "subtitle": "시장 데이터 정밀 검증",
        "kpis": [
            {"label": "감시 마켓", "value": f"{monitor_markets}", "unit": "개"},
            {"label": "최근 업데이트", "value": BRIEF_AT or now.strftime("%H:%M"), "unit": "KST"},
            {"label": "검증 상태", "value": "정상", "unit": "가동 중"},
        ],
        "coverage": ["축구", "야구", "농구", "배구"],
        "rules": ANALYSIS_RULES,
        "ev_bands": EV_BANDS_ROWS,
        "ev_bands_meta": EV_BANDS_META,
        "status": [
            {"title": "전 경기 배당 수집", "desc": "발매 마켓 전수 확인", "state": "완료"},
            {"title": "라인 변동 점검", "desc": "변동 폭과 시장 반응 추적", "state": "진행"},
            {"title": "출전 정보 반영", "desc": "부상·결장 소식 갱신", "state": "진행"},
            {"title": "확정 결과 정산", "desc": "지난 경기 결과 자동 대조", "state": "완료"},
        ],
        "highlights": highlights,
    },
    "settlement": {
        "title": "정산실",
        "subtitle": "12월 실전 정산",
        "season": season,
        "balance": BALANCE,
        "pending": {
            "n": len(unsettled),
            "stake": pending_stake,
            "items": [
                {
                    "round": label_of(r)[0],
                    "desc": label_of(r)[1],
                    "odds": label_of(r)[2],
                    "stake": float(r["bet_amount"]),
                    "exp": float(r["expected_payout"] or round(float(r["bet_amount"]) * float(r["total_odds"] or 1))),
                }
                for r in reversed(unsettled)
            ],
        },
        "history": history_dec,
        "preseason": {
            "label": "11월 프리시즌 테스트",
            "period": "11/22~11/29",
            **nov,
            "history": history_nov,
        },
    },
    "lounge": {
        "title": "휴게실",
        "subtitle": "12월 목표 · 누적 손익",
        "goal": {"target": GOAL_TARGET, "current": season["profit"],
                 "pct": round(season["profit"] / GOAL_TARGET * 100, 1),
                 "caption": "원금 제외 순수익 기준 · 매일 13:00 리포트로 갱신"},
        "equity_curve": equity,
        "message": {
            "title": "송이의 한마디",
            "body": lounge_message(),
            "sign": "— 송이",
        },
        "rules": [
            "검증 기준을 통과한 경기만 집행",
            "단폴 중심 · 조합은 확인된 것만 소액",
            "모든 구매와 정산은 장부에 그대로 기록",
            "12월 목표: 원금 제외 순수익 100만 원",
        ],
    },
    "schedule": load_schedule(),
}

out = os.path.join(BASE, "data.json")
json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({"12월": season, "11월": nov, "balance": BALANCE,
                  "monitor_markets": monitor_markets, "checked_at": checked_at,
                  "schedule": [s["name"] for s in data["schedule"]]}, ensure_ascii=False, indent=1))
print("wrote", out, os.path.getsize(out), "bytes")

# index.html 오프라인 폴백 블록도 같은 데이터로
html_path = os.path.join(BASE, "index.html")
html = open(html_path, encoding="utf-8").read()
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
new_html, n = re.subn(r"/\*FALLBACK_START\*/.*?/\*FALLBACK_END\*/",
                      "/*FALLBACK_START*/" + payload + "/*FALLBACK_END*/", html, flags=re.S)
if n == 1:
    open(html_path, "w", encoding="utf-8").write(new_html)
    print("index.html fallback refreshed")
else:
    print("WARN: fallback block not found (%d)" % n)
