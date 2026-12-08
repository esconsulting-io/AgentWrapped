#!/usr/bin/env python3
"""One person's engineering year from GitHub, as ES Wrapped facts and draft pages.

Usage:
  python3 github_stats.py --login <github username> --year 2026 --out out/eng
  python3 github_stats.py --from-json saved_response.json --year 2026 --out out/eng

With --login it runs one GraphQL query through the GitHub CLI (`gh api graphql`), so `gh` must
already be signed in on this machine as someone who can see the person's contributions
(usually the person themselves). Never ask for a token in the chat. Without gh, the person
can run the same query (printed with --print-query) and share the saved JSON.

Writes out/facts.json, out/fact-sheet.md and out/pages-draft.json.
Private repository names are never put on a page: this is for LinkedIn.
"""
import argparse, json, subprocess, sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

QUERY = """query($login:String!,$from:DateTime!,$to:DateTime!,$q:String!){
  user(login:$login){
    name login
    contributionsCollection(from:$from,to:$to){
      totalCommitContributions totalPullRequestContributions totalPullRequestReviewContributions
      totalIssueContributions restrictedContributionsCount totalRepositoriesWithContributedCommits
      contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } }
      commitContributionsByRepository(maxRepositories:50){
        repository{ nameWithOwner isPrivate primaryLanguage{ name } } contributions{ totalCount } }
      pullRequestContributions(first:1, orderBy:{direction:ASC}){
        nodes{ occurredAt pullRequest{ title repository{ isPrivate nameWithOwner } } } }
    }
  }
  merged: search(type:ISSUE, query:$q, first:1){ issueCount }
}"""


def fmt_date(d):
    return d.strftime("%B ") + str(d.day)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--login")
    ap.add_argument("--from-json")
    ap.add_argument("--year", type=int, default=date.today().year)
    ap.add_argument("--end", help="YYYY-MM-DD, default today")
    ap.add_argument("--out", default="out/eng")
    ap.add_argument("--print-query", action="store_true")
    a = ap.parse_args()
    end = datetime.strptime(a.end, "%Y-%m-%d").date() if a.end else date.today()
    start = date(a.year, 1, 1)
    if end.year != a.year:
        end = date(a.year, 12, 31)
    if a.print_query:
        print(QUERY)
        print(json.dumps({"login": "<login>", "from": f"{start}T00:00:00Z", "to": f"{end}T23:59:59Z",
                          "q": f"author:<login> is:pr is:merged merged:{start}..{end}"}, indent=1))
        return
    if a.from_json:
        resp = json.loads(Path(a.from_json).read_text())
    elif a.login:
        cmd = ["gh", "api", "graphql", "-f", f"query={QUERY}", "-F", f"login={a.login}",
               "-F", f"from={start}T00:00:00Z", "-F", f"to={end}T23:59:59Z",
               "-F", f"q=author:{a.login} is:pr is:merged merged:{start}..{end}"]
        try:
            resp = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
        except FileNotFoundError:
            sys.exit("The GitHub CLI (gh) is not installed here. Use --print-query and ask the person to run it, or ask for their numbers.")
        except subprocess.CalledProcessError as e:
            sys.exit("gh could not run the query (not signed in, or no access):\n" + e.stderr.strip())
    else:
        sys.exit("Give --login or --from-json")

    data = resp.get("data", resp)
    u = data["user"]; cc = u["contributionsCollection"]
    days = [(date.fromisoformat(d["date"]), d["contributionCount"]) for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    days = [(d, n) for d, n in days if start <= d <= end]
    facts, missing = {}, []
    def fact(fid, label, value, display, how, page):
        facts[fid] = dict(label=label, value=value, display=display, how=how, page=page, public=True, approximate=False)

    total = sum(n for _, n in days)
    fact("contributions", "GitHub contributions", total, f"{total:,}", "Contribution calendar total (commits, pull requests, reviews, issues). Private work counts only if the person shows private contributions on their profile", "counter")
    fact("commits", "Commits", cc["totalCommitContributions"], f"{cc['totalCommitContributions']:,}", "Commit contributions in the date range", "bigNumber")
    fact("prs_opened", "Pull requests opened", cc["totalPullRequestContributions"], f"{cc['totalPullRequestContributions']:,}", "Pull request contributions", "statement")
    merged = (data.get("merged") or {}).get("issueCount")
    if merged is not None:
        fact("prs_merged", "Pull requests merged", merged, f"{merged:,}", "Search: author's pull requests merged in the date range (public plus any private repos the signed-in account can see)", "statement")
    fact("reviews", "Code reviews", cc["totalPullRequestReviewContributions"], f"{cc['totalPullRequestReviewContributions']:,}", "Pull request review contributions", "reveal")
    fact("repos", "Repositories committed to", cc["totalRepositoriesWithContributedCommits"], str(cc["totalRepositoriesWithContributedCommits"]), "Repositories with at least one commit", "crate")
    if days:
        bd, bn = max(days, key=lambda x: x[1])
        fact("busiest_day", "Busiest coding day", bd.isoformat(), f"{fmt_date(bd)}, {bn} contributions", "Day with the most contributions", "moment")
        best = cur = 0; s_end = None; run_start = None; best_start = None
        for d, n in days:
            if n > 0:
                cur += 1
                if cur == 1:
                    run_start = d
                if cur > best:
                    best, best_start, s_end = cur, run_start, d
            else:
                cur = 0
        fact("streak", "Longest streak", best, f"{best} days in a row" + (f" ({fmt_date(best_start)} to {fmt_date(s_end)})" if best_start else ""), "Most consecutive days with at least one contribution", "reveal")
        active = sum(1 for _, n in days if n > 0)
        fact("active_days", "Days with contributions", active, f"{active} of {len(days)} days", "Days with at least one contribution", "statement")
        wk = sum(n for d, n in days if d.weekday() >= 5)
        if total:
            fact("weekend_share", "Contributions on weekends", round(wk / total, 3), f"{wk/total:.0%}", "Saturday and Sunday contributions", "statement")
        first = next(((d, n) for d, n in days if n > 0), None)
        if first:
            fact("first_contribution", "First contribution of the year", first[0].isoformat(), fmt_date(first[0]), "First day with any contribution", "moment")
    langs = Counter()
    private_repos = 0
    for r in cc["commitContributionsByRepository"]:
        n = r["contributions"]["totalCount"]; repo = r["repository"]
        langs[(repo.get("primaryLanguage") or {}).get("name") or "Other"] += n
        private_repos += 1 if repo["isPrivate"] else 0
    if langs:
        lt = sum(langs.values())
        fact("languages", "Top languages (by commits)", [[l, round(n / lt * 100, 1)] for l, n in langs.most_common(5)],
             ", ".join(f"{l} {n/lt:.0%}" for l, n in langs.most_common(5)), "Commits per repository, grouped by each repository's main language", "mix")
    pub = [r["repository"]["nameWithOwner"] for r in cc["commitContributionsByRepository"] if not r["repository"]["isPrivate"]]
    if private_repos:
        missing.append(f"{private_repos} of the repositories are private. Their names stay off the pages; they count toward totals and languages only.")
    if cc.get("restrictedContributionsCount"):
        missing.append(f"{cc['restrictedContributionsCount']} private contributions are hidden from the calendar details. Totals include them only if the person shows private contributions on their profile.")
    prn = (cc.get("pullRequestContributions") or {}).get("nodes") or []
    if prn:
        pr = prn[0]; when = datetime.fromisoformat(pr["occurredAt"].replace("Z", "+00:00"))
        title = pr["pullRequest"]["title"] if not pr["pullRequest"]["repository"]["isPrivate"] else None
        fact("first_pr", "First pull request of the year", when.date().isoformat(), fmt_date(when) + (f": {title}" if title else " (private repository, title hidden)"), "Earliest pull request contribution", "moment")

    F = facts
    pages = []
    pages.append({"type": "counter", "number": F["contributions"]["value"], "line": "GitHub contributions this year.", "kicker": "Commit by commit.", "bg": "bands", "_fact": "contributions"})
    pages.append({"type": "bigNumber", "setup": "You shipped a lot of code", "setupSub": "We counted every commit.", "number": F["commits"]["value"], "unit": "commits",
                  "steps": ["Nice", "Keep going", "Bravo", "Ship it"], "bg": "swoosh", "_fact": "commits"})
    if "prs_merged" in F:
        pages.append({"type": "statement", "line": f"{F['prs_merged']['display']} pull requests merged", "sub": f"And {F['reviews']['display']} reviews to keep everyone honest.", "bg": "corner", "_fact": "prs_merged"})
    if "streak" in F:
        pages.append({"type": "reveal", "question": "How long could you keep it going?", "questionSub": "Let's see your best streak.", "answerLead": "You shipped something",
                      "answer": str(F["streak"]["value"]), "answerNote": "days in a row.", "bg": "low", "_fact": "streak"})
    if "languages" in F:
        pages.append({"type": "mix", "title": "Your languages", "items": [{"name": l, "value": v} for l, v in F["languages"]["value"]], "note": "Share of your commits", "bg": "top", "_fact": "languages"})
    if "busiest_day" in F:
        bd = date.fromisoformat(F["busiest_day"]["value"])
        pages.append({"type": "moment", "setup": "Your busiest coding day", "date": fmt_date(bd), "reveal": "The day the keyboard got a workout",
                      "detail": F["busiest_day"]["display"].split(", ")[1], "bg": "corner", "_fact": "busiest_day"})
    if pub:
        pages.append({"type": "crate", "line": f"You committed to {F['repos']['display']} repositories", "sub": "Flip through the public ones.", "cards": [p.split("/")[-1] for p in pub[:8]], "bg": "corner", "_fact": "repos",
                      "_todo": "Check no repository name is or contains a client name; drop any that do. Then check the person is happy to show the rest."})
    else:
        pages.append({"type": "statement", "line": f"You committed to {F['repos']['display']} repositories", "sub": "Most of them are secret. We respect that.", "bg": "corner", "_fact": "repos"})

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "facts.json").write_text(json.dumps(dict(login=u["login"], name=u.get("name"), start=str(start), end=str(end), facts=facts, missing=missing), indent=1))
    (out / "pages-draft.json").write_text(json.dumps(dict(pages=pages), indent=1, ensure_ascii=False))
    lines = [f"# Engineering fact sheet: {u.get('name') or u['login']}, {start} to {end}", "", "| Fact | Value | How it was counted | Page |", "|---|---|---|---|"]
    lines += [f"| {f['label']} | {f['display']} | {f['how']} | {f['page']} |" for f in facts.values()]
    lines += ["", "## Notes", ""] + [f"- {m}" for m in missing] + ["", f"Source: GitHub contributions for {u['login']}."]
    (out / "fact-sheet.md").write_text("\n".join(lines) + "\n")
    print(f"Wrote {out}/fact-sheet.md, facts.json, pages-draft.json")


if __name__ == "__main__":
    main()
