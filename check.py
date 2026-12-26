import json, os, time, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

GROUP = "5.1"
URL = "https://raw.githubusercontent.com/mrkaktuz/outages-data/data/dtek-oem.json"
KYIV = ZoneInfo("Europe/Kyiv")

def local(s):
    return datetime.fromisoformat(s).astimezone(KYIV)

data = json.load(urllib.request.urlopen(f"{URL}?t={int(time.time())}", timeout=30))
if not (data.get("status") or {}).get("ok", True):
    raise SystemExit("Источник сообщает о сбое, пропускаем")

try:
    with open("state.json", encoding="utf-8") as f:
        old = json.load(f)
except FileNotFoundError:
    old = None

published = {datetime.fromtimestamp(int(k), KYIV).date().isoformat()
             for k in data.get("raw", {}).get("fact", {}).get("data", {})}
today = datetime.now(KYIV).date()
new, messages = {}, []

for day in (today.isoformat(), (today + timedelta(days=1)).isoformat()):
    items = sorted((local(i["start"]), local(i["end"]), i["kind"])
                   for i in data["schedules"][GROUP]["intervals"]
                   if i["origin"] == "fact" and local(i["start"]).date().isoformat() == day)
    merged = []
    for s, e, k in items:
        if merged and merged[-1][1] == s and merged[-1][2] == k:
            merged[-1][1] = e
        else:
            merged.append([s, e, k])

    previous = (old or {}).get(day)
    if day not in published and not merged:
        if previous is not None:
            new[day] = previous
        continue

    lines = [f"{s:%H:%M}–{e:%H:%M}" + (" (возможно)" if k == "possible" else "")
             for s, e, k in merged]
    new[day] = lines
    if old is not None and previous != lines:
        title = "График изменён" if previous is not None else "Опубликован график"
        body = "\n".join(lines) or "Отключений по графику нет"
        messages.append(f"{title} на {day[8:]}.{day[5:7]}\n{body}")

if old is None:
    messages.append(f"Уведомления для очереди {GROUP} включены")

for text in messages:
    payload = {"topic": os.environ["NTFY_TOPIC"], "title": f"Свет, очередь {GROUP}", "message": text}
    urllib.request.urlopen(urllib.request.Request(
        "https://ntfy.sh/", data=json.dumps(payload).encode()), timeout=30)

with open("state.json", "w", encoding="utf-8") as f:
    json.dump(new, f, ensure_ascii=False)
