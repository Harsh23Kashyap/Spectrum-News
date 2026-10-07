"""Claim-support judge. For every sentence with [n] citations, ask a cheap model whether source n supports it.
Usage: judge2.py TAG [TAG...]  (reads /tmp/nn/bench_out/TAG/*.json, writes /tmp/nn/bench_out/TAG.judged2.json, prints a summary)"""
import json, os, re, sys, glob, statistics
from concurrent.futures import ThreadPoolExecutor
from openai import OpenAI
client = OpenAI(api_key=open("/tmp/nn/.oai").read().strip())
MODEL = "gpt-6-luna"
HONEST = re.compile(r"no relevant articles|limited|not enough|insufficient|do not establish|does not (?:say|give|identify|establish)|no (?:reliable )?(?:coverage|sources|information)|could not find|cannot confirm|unclear", re.I)

def judge_claim(claim, src):
    msg = ("Source text:\n%s\n\nClaim:\n%s\n\nDoes the source text support the claim? Answer with exactly one word: "
           "supported, partial, or unsupported." % (src[:12000], claim))
    try:
        r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": msg}])
        w = (r.choices[0].message.content or "").strip().lower()
        return "supported" if w.startswith("supported") else "partial" if w.startswith("partial") else "unsupported"
    except Exception:
        return "error"

def claims_of(text, cites):
    body = text.split("### Sources")[0]
    out = []
    for line in re.split(r"(?<=[.!?])\s+|\n", body):
        ns = [int(x) for x in re.findall(r"\[(\d+)\]", line)]
        clean = re.sub(r"\s*\[\d+\]", "", line).strip(" -*#")
        if ns and len(clean) > 25:
            srcs = [cites[n - 1] for n in ns if 1 <= n <= len(cites)]
            if srcs:
                out.append((clean, " | ".join("%s. %s. %s" % (s.get("title", ""), s.get("abstract", ""), s.get("summary", "")) for s in srcs)))
    return out

def run(tag):
    rows = []
    previous_path = "/tmp/nn/bench_out/%s.judged2.json" % tag
    previous = {r["n"]: r for r in json.load(open(previous_path))} if os.path.exists(previous_path) else {}
    for f in sorted((f for f in glob.glob("/tmp/nn/bench_out/%s/*.json" % tag) if os.path.basename(f)[:-5].isdigit()), key=lambda p: int(os.path.basename(p)[:-5])):
        try: d = json.load(open(f))
        except Exception: continue
        if d.get("result") is None:
            raise ValueError("Incomplete result: " + f)
        res = d["result"]
        text = res.get("end_output") or ""; cites = res.get("citations_obj") or []
        old = previous.get(os.path.basename(f)[:-5])
        if old and old.get("cites") == len(cites) and old.get("answer_len") == len(text) and not old.get("errors"):
            rows.append(old)
            continue
        cl = claims_of(text, cites)
        with ThreadPoolExecutor(6) as ex: verdicts = list(ex.map(lambda c: judge_claim(*c), cl))
        tm = (res.get("timing_metrics") or {})
        rows.append(dict(n=os.path.basename(f)[:-5], cat=d["cat"], q=d["q"], cites=len(cites), claims=len(cl),
                         supported=verdicts.count("supported"), partial=verdicts.count("partial"), unsupported=verdicts.count("unsupported"),
                         errors=verdicts.count("error"), full_text=sum(s.get("content_access") == "full_text" for s in cites), honest=bool(HONEST.search(text)), answer_len=len(text)))
    json.dump(rows, open("/tmp/nn/bench_out/%s.judged2.json" % tag, "w"))
    return rows

def summary(tag, rows):
    claims = sum(r["claims"] for r in rows)
    counts = {k: sum(r[k] for r in rows) for k in ("supported", "partial", "unsupported", "errors")}
    print(json.dumps(dict(tag=tag, n=len(rows), cited=sum(r["cites"] > 0 for r in rows), claims=claims,
        counts=counts, rates={k: round(100*v/claims, 1) if claims else None for k,v in counts.items()},
        full_text=sum(r["full_text"] for r in rows), citation_docs=sum(r["cites"] for r in rows),
        fake_topics_cited=sum(r["cat"]=="nocoverage" and r["cites"]>0 for r in rows),
        fake_topics_n=sum(r["cat"]=="nocoverage" for r in rows))))

if __name__ == "__main__":
    for t in sys.argv[1:]: summary(t, run(t))
