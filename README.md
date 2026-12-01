# Songyi Office

송이 프로토 본부 실시간 오피스 대시보드 — 레이더실 · 지휘실 · 데이터 분석실 · 정산실 · 일정 · 휴게실.

**Live: https://korkkkmini.github.io/songyi-office/**

## 구성

| 파일 | 용도 |
| --- | --- |
| `index.html` | 인터랙티브 오피스 웹앱 (탭 전환 · 3D 맵 핀 · 모션 토글 · 실시간 카운트다운) |
| `data.json` | 최신 현황 데이터 (앱이 fetch, 실패 시 index.html 내장값 사용) |
| `office.png` / `office.webp` | 3D 오피스 맵 (webp 우선, png 폴백) |
| `build_data.py` | 장부 · 레이더 상태 · 스케줄에서 `data.json` 재생성 + 내장 폴백 동기화 |

## 화면 구성 메모

- **결과 대기 카드** (`#waitCard`): 오피스 탭에서 상단 가동 상태 카드와 3D 오피스 맵 사이에 놓인다. `data.json`의 `settlement.waiting`이 1건 이상일 때만 나타나고 0건이면 DOM에서 숨김(`.hide`). 항목은 `waiting[]`의 `round`·`fold_label`(예: 142회차 · 2폴), `short`(예: `6914 휴스턴 U223.5 · 6922 밀워키 O226.5`), `date`·`bought`(구매 시각), `stake`·`odds_value`·`expect`로 그린다. `short`는 `build_data.py`의 `short_picks()`가 `picks_summary`를 다리별로 줄여 만든다.

## 데이터 갱신

```
python3 build_data.py          # data.json + index.html 내장 폴백 재생성
git add -A && git commit -m "Refresh data" && git push
```

GitHub Pages가 `main` 브랜치 root에서 정적 서빙하며, push 후 30~90초 안에 반영됩니다.

## 예치금 계산

`예치금 = BASE_BALANCE_1130(11/30 충전 직후 실확인 100,030원) − 시즌(11/30~) 집행 합계 + 시즌 적중금 합계`

장부(`../pickle_purchase_ledger.csv`)의 11/30 이후 행을 자동으로 합산하므로, 구매·정산이 장부에 기록되면 `build_data.py` 재실행만으로 잔여 예치금이 맞춰집니다. 재충전할 때만 `build_data.py`의 `BASE_BALANCE_1130` 값을 실제 헤더 예치금으로 고칩니다.

개인정보 없이 프로토 본부 현황·통계·스케줄만 담은 공개 대시보드입니다.
