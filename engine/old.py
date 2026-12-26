"""Only by hand, once: the videos of the channel this was before (The Inner Circle Society).

python -m engine.old list       # shows them
python -m engine.old private    # hides them, also the ones that wait for their time
"""
import sys

from . import google_io
from .bot import Memory

yt = google_io.YouTube("YT_REFRESH_TOKEN")
memory = Memory()
ours = {(memory.read(n) or {}).get("video") for n in memory.names if n.startswith("done_")}
page, ids = None, []
uploads = yt.channel()["contentDetails"]["relatedPlaylists"]["uploads"]
while True:
    r = yt.svc.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=page).execute(num_retries=3)
    ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
    if not (page := r.get("nextPageToken")):
        break
print(f"[old] the channel has {len(ids)} uploads, {yt.channel()[chr(115) + "nippet"]["title"]}")
for k in range(0, len(ids), 50):
    for v in yt.svc.videos().list(part="snippet,status,statistics,contentDetails", id=",".join(ids[k:k + 50])).execute(num_retries=3).get("items", []):
        if v["id"] in ours or v["snippet"]["publishedAt"] > "2026-12-26T01:40:00Z":
            continue
        st = v["status"]
        if sys.argv[1] == "private" and (st["privacyStatus"] != "private" or st.get("publishAt")):
            keep = {x: st[x] for x in ("license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids") if x in st}
            st = yt.svc.videos().update(part="status", body={"id": v["id"], "status": keep | {"privacyStatus": "private"}}).execute(num_retries=3)["status"]
        print(f"[old] {v['snippet']['title']} | {v['contentDetails']['duration']} | uploaded {v['snippet']['publishedAt'][:10]} | {v.get('statistics', {}).get('viewCount', 0)} views | now {st['privacyStatus']}{' until ' + st['publishAt'] if st.get('publishAt') else ''}")
