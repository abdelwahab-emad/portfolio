#!/usr/bin/env python3
"""Fetch coding-platform stats and write stats.json. Standard library only.
If one platform fails, its previous values in stats.json are kept."""
import json, os, sys, datetime, urllib.request

CF = "Abdelwahab"
LC = "abdelwahab_123"
AC = "abdelwahab"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stats.json")
UA = {"User-Agent": "Mozilla/5.0 (portfolio-stats-updater)"}


def get(url, data=None, headers=None):
    h = dict(UA)
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def codeforces():
    info = get(f"https://codeforces.com/api/user.info?handles={CF}")["result"][0]
    hist = get(f"https://codeforces.com/api/user.rating?handle={CF}")["result"]
    subs = get(f"https://codeforces.com/api/user.status?handle={CF}")["result"]
    solved = {
        (s["problem"].get("contestId"), s["problem"]["index"], s["problem"]["name"])
        for s in subs if s.get("verdict") == "OK"
    }
    return {
        "rating": info.get("rating"),
        "maxRating": info.get("maxRating"),
        "rank": info.get("rank"),
        "contests": len(hist),
        "bestRank": min((c["rank"] for c in hist), default=None),
        "solved": len(solved),
    }


def leetcode():
    q = """query($u:String!){
      matchedUser(username:$u){submitStats{acSubmissionNum{difficulty count}}}
      userContestRanking(username:$u){rating attendedContestsCount}
    }"""
    body = json.dumps({"query": q, "variables": {"u": LC}}).encode()
    d = get("https://leetcode.com/graphql", body,
            {"Content-Type": "application/json", "Referer": "https://leetcode.com"})["data"]
    ac = {x["difficulty"]: x["count"] for x in d["matchedUser"]["submitStats"]["acSubmissionNum"]}
    rk = d.get("userContestRanking") or {}
    return {
        "solved": ac.get("All"),
        "easy": ac.get("Easy"),
        "medium": ac.get("Medium"),
        "hard": ac.get("Hard"),
        "contestRating": round(rk["rating"]) if rk.get("rating") else None,
        "contests": rk.get("attendedContestsCount"),
    }


def atcoder_color(r):
    for limit, name in [(400, "gray"), (800, "brown"), (1200, "green"), (1600, "cyan"),
                        (2000, "blue"), (2400, "yellow"), (2800, "orange")]:
        if r < limit:
            return name
    return "red"


def atcoder():
    hist = get(f"https://atcoder.jp/users/{AC}/history/json")
    rated = [h for h in hist if h.get("IsRated")]
    rating = rated[-1]["NewRating"] if rated else None
    out = {"rating": rating, "ratedMatches": len(rated),
           "color": atcoder_color(rating) if rating is not None else None}
    try:
        out["solved"] = get(f"https://kenkoooo.com/atcoder/atcoder-api/v3/user/ac_rank?user={AC}")["count"]
    except Exception as e:  # solved count comes from a third-party API; keep going without it
        print("atcoder solved failed:", e, file=sys.stderr)
    return out


def main():
    try:
        with open(OUT) as f:
            stats = json.load(f)
    except Exception:
        stats = {}
    failed = 0
    for key, fn in (("codeforces", codeforces), ("leetcode", leetcode), ("atcoder", atcoder)):
        try:
            new = fn()
            old = stats.get(key, {})
            # never overwrite a known value with null
            stats[key] = {**old, **{k: v for k, v in new.items() if v is not None}}
        except Exception as e:
            failed += 1
            print(f"{key} failed:", e, file=sys.stderr)
    stats["updated"] = datetime.date.today().isoformat()
    with open(OUT, "w") as f:
        json.dump(stats, f, indent=2)
        f.write("\n")
    sys.exit(1 if failed == 3 else 0)


if __name__ == "__main__":
    main()
