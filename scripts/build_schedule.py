"""Google 캘린더(iCal)에서 공개할 강의 일정만 골라 data/schedule.json을 만든다.

공개 규칙
- START_DATE(2026-12-01) 이후 일정만 내보낸다.
- 제목이 "[기관]"으로 시작하는 일정만 내보낸다. 태그가 없는 일정은 개인 일정으로 보고 뺀다.
- EXCLUDE에 적은 일정은 태그가 있어도 뺀다.
- 제목, 시작, 종료만 내보낸다. 설명, 장소, 참석자는 내보내지 않는다.

입력
- CALENDAR_ICS_URL: 캘린더의 iCal 주소(비공개 주소 권장). GitHub Actions 비밀값으로 넣는다.
- CALENDAR_ICS_FILE: 로컬 시험용 .ics 파일 경로(있으면 URL 대신 쓴다).
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events

KST = ZoneInfo("Asia/Seoul")
START_DATE = dt.date(2026, 12, 1)
MONTHS_AHEAD = 12
TAG = re.compile(r"^\s*\[[^\]]+\]")
# 태그가 있어도 공개하지 않을 일정. 제목에 이 글자가 들어 있으면 뺀다
EXCLUDE = ["[잇츠스터디] 결과공유회"]
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "schedule.json")


def load_ics() -> bytes:
    path = os.environ.get("CALENDAR_ICS_FILE")
    if path:
        with open(path, "rb") as f:
            return f.read()
    url = os.environ.get("CALENDAR_ICS_URL", "").strip()
    if not url:
        sys.exit("CALENDAR_ICS_URL이 비어 있다.")
    req = urllib.request.Request(url, headers={"User-Agent": "schedule-builder"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return res.read()


def main() -> None:
    cal = icalendar.Calendar.from_ical(load_ics())
    today = dt.datetime.now(KST).date()
    end_date = (today.replace(day=1) + dt.timedelta(days=31 * (MONTHS_AHEAD + 1))).replace(day=1)

    events = []
    for ev in recurring_ical_events.of(cal).between(START_DATE, end_date):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        title = " ".join(str(ev.get("SUMMARY", "")).split())
        if not TAG.match(title) or any(x in title for x in EXCLUDE):
            continue
        start = ev["DTSTART"].dt
        end = ev["DTEND"].dt if ev.get("DTEND") else start
        all_day = not isinstance(start, dt.datetime)
        if all_day:
            last = end - dt.timedelta(days=1) if end > start else start  # iCal 종일 일정의 종료일은 다음 날이다
            item = {"title": title, "allDay": True, "start": start.isoformat(), "end": last.isoformat()}
            first_day = start
        else:
            s = start.astimezone(KST) if start.tzinfo else start.replace(tzinfo=KST)
            e = end.astimezone(KST) if end.tzinfo else end.replace(tzinfo=KST)
            item = {"title": title, "allDay": False,
                    "start": s.strftime("%Y-%m-%dT%H:%M"), "end": e.strftime("%Y-%m-%dT%H:%M")}
            first_day = s.date()
        if first_day < START_DATE:
            continue
        events.append(item)

    events.sort(key=lambda x: (x["start"][:10], x["allDay"] is False, x["start"], x["title"]))
    data = {"from": START_DATE.isoformat(), "timezone": "Asia/Seoul", "events": events}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(events)}건 저장")


if __name__ == "__main__":
    main()
