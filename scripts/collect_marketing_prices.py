"""Rate-limited public Starlink marketing price observation collector.

This is an opt-in review tool, not a production integration or checkout scraper.
Read robots directives at every run, one request at a time, >=10-second gap.
Stop on denied/throttled access or unexpected errors; record local 404/422 without retrying.
Only save selected factual price fields, never full JSON or product IDs.
"""
import argparse, csv, json, re, time, math, os, sys, tempfile
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.robotparser import RobotFileParser

HOST="https://starlink.com"
ENDPOINT=HOST+"/api/webagg/v1/public/marketing/availability"
AGENT="SatelliteIndexPriceResearch/1.0 (+https://satelliteindex.com/)"
TYPES={1:"Residential",8:"Roam"}
FIELDS=("country","invitation_type","offer_family","kind","name","currency","customer_facing_price","adjusted_price","base_price","price_tax_exclusive","billing_cadence","promo_end_date","duration_months","source_url","checked_at")
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None
def utc():return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def source(code,typ):return ENDPOINT+"?"+urlencode({"invitationTypeCode":typ,"isoCountryCode":code})
def numeric(x):
    if x is None:return None
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or x<0:raise ValueError("Invalid numeric field")
    return x
def string(x,maxlen=160):
    if x is None:return None
    if not isinstance(x,str) or len(x)>maxlen or any(c in x for c in "\r\n\x00"):raise ValueError("Invalid label")
    return x
def extract(payload,country,typ,checked):
    if not isinstance(payload,dict) or not isinstance(payload.get("isAvailable"),bool):raise ValueError("Unexpected marketing schema")
    iso=payload.get("isoCurrencyCode")
    if iso is not None and not re.fullmatch("[A-Z]{3}",iso):raise ValueError("Invalid currency")
    rows=[]
    for section,kind in (("subscriptions","subscription"),("kits","kit"),("dataBlocks","data_block")):
        products=payload.get(section)
        if products is None:continue
        if not isinstance(products,list):raise ValueError("Unexpected products")
        for p in products:
            name=string(p.get("name"))
            if not name:raise ValueError("Unnamed product")
            currency=p.get("isoCurrencyCode") or iso
            if not currency or not re.fullmatch("[A-Z]{3}",currency):raise ValueError("Invalid product currency")
            region=p.get("regionCode")
            if region not in (None,country):raise ValueError("Product region differs from request; review")
            rows.append({"country":country,"invitation_type":typ,"offer_family":TYPES[typ],"kind":kind,
              "name":name,"currency":currency,"customer_facing_price":numeric(p.get("customerFacingPrice")),
              "adjusted_price":numeric(p.get("adjustedPrice")),"base_price":numeric(p.get("price")),
              "price_tax_exclusive":numeric(p.get("priceTaxExclusive")),
              "billing_cadence":string(p.get("billingCadence")),"promo_end_date":string(p.get("promoEndDate")),
              "duration_months":numeric(p.get("durationInMonths")),"source_url":source(country,typ),"checked_at":checked})
    return {"country":country,"invitation_type":typ,"source_url":source(country,typ),"checked_at":checked,
            "marketing_is_available":payload["isAvailable"],"currency":iso,"status":"ok","row_count":len(rows)},rows
def identity(row):return tuple(row[k] for k in ("country","invitation_type","kind","name","currency","billing_cadence"))
def comparison(old,new):
    def grouped(rows):
        g={}
        for r in rows:g.setdefault(identity(r),[]).append(r)
        return g
    prev=grouped(old["observations"]);now=grouped(new["observations"])
    comparable={(x["country"],x["invitation_type"]) for x in old["checks"] if x["status"]=="ok"} & {(x["country"],x["invitation_type"]) for x in new["checks"] if x["status"]=="ok"}
    changes=[]
    for k in sorted(prev.keys()|now.keys(),key=str):
        if k[:2] not in comparable:continue
        a,b=prev.get(k,[]),now.get(k,[])
        if len(a)>1 or len(b)>1:continue  # ambiguous labels require manual review
        fields=("customer_facing_price","adjusted_price","base_price","price_tax_exclusive","promo_end_date","duration_months")
        if not a or not b:changes.append({"identity":k,"change":"newly_observed" if b else "not_observed_in_new_snapshot"})
        else:
            diff={f:[a[0][f],b[0][f]] for f in fields if a[0][f]!=b[0][f]}
            if diff:changes.append({"identity":k,"change":"observed_field_change","fields":diff})
    return changes
def request_pairs(inv,args):
    codes_allowed={x["code"] for x in inv["countries"] if x["provider_map_status"] in ("launched","available","exclude")}
    if args.request_plan:
        if args.country or args.start!=0:raise ValueError("Request plan cannot be combined with country/start")
        manifest=json.loads(args.request_plan.read_text(encoding="utf-8"))
        pairs=[(r["country"],r["invitation_type"]) for r in manifest["requests"]]
        if not pairs or len(pairs)!=len(set(pairs)) or any(c not in codes_allowed or t not in TYPES for c,t in pairs):raise ValueError("Invalid or duplicate request-plan entries")
        return pairs[:args.max_requests]
    codes=args.country or sorted(codes_allowed)
    if len(set(codes))!=len(codes) or any(x not in codes_allowed for x in codes):raise ValueError("Use unique covered/split inventory codes")
    pairs=[(c,t) for c in codes for t in args.types]
    if args.start<0 or args.start>=len(pairs):raise ValueError("Invalid start offset")
    return pairs[args.start:args.start+args.max_requests]

def local_unprocessable(error):
    """A 404/422 only is a local unknown; explicit access denial still stops the run."""
    if not isinstance(error,HTTPError) or error.code not in (404,422):return False
    # Never retain or print the error body. Respect explicit denial/limits even on mislabeled HTTP responses.
    try:body=error.read(16384).decode("utf-8",errors="replace").lower()
    except (OSError,AttributeError):return False
    return not any(token in body for token in ("access denied","access forbidden","forbidden","captcha","rate limit","too many requests","request blocked","bot protection","not authorized","unauthorized"))

def run(args):
    inv=json.loads(args.inventory.read_text(encoding="utf-8"))
    requests=request_pairs(inv,args)
    args.out.mkdir(parents=True,exist_ok=True)
    lock=Path(tempfile.gettempdir())/"satelliteindex-starlink-marketing-collector.lock"
    fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    os.close(fd)
    opener=build_opener(NoRedirect());last=None;delay=max(10,args.delay)
    checks=[];rows=[];stop=None
    def get(url):
        nonlocal last
        if last is not None:time.sleep(max(0,delay-(time.monotonic()-last)))
        last=time.monotonic()
        req=Request(url,headers={"User-Agent":AGENT,"Accept":"application/json,text/plain"})
        with opener.open(req,timeout=30) as response:
            data=response.read(3_000_001)
            if len(data)>3_000_000:raise ValueError("Response too large")
            if response.geturl()!=url:raise ValueError("Unexpected URL")
            return data
    try:
        robots=get(HOST+"/robots.txt").decode("utf-8")
        parser=RobotFileParser();parser.parse(robots.splitlines())
        crawl=parser.crawl_delay(AGENT) or parser.crawl_delay("*")
        if crawl is not None:delay=max(delay,crawl)
        if not all(parser.can_fetch(AGENT,source(c,t)) for c,t in requests):raise ValueError("Robots excludes request")
        for code,typ in requests:
            url=source(code,typ); stamp=utc()
            try:
                result=json.loads(get(url).decode("utf-8"))
                check,observations=extract(result,code,typ,utc());checks.append(check);rows.extend(observations)
            except (HTTPError,URLError,ValueError,UnicodeDecodeError) as e:
                status=f"http_{e.code}" if isinstance(e,HTTPError) else "request_or_schema_error"
                checks.append({"country":code,"invitation_type":typ,"source_url":url,"checked_at":stamp,"status":status,
                              "retry_after":e.headers.get("Retry-After") if isinstance(e,HTTPError) else None})
                if local_unprocessable(e):continue
                stop=status
                break
        output={"schema_version":1,"generated_at":utc(),"scope":"Provider public marketing list prices; no checkout, shipping, tax conclusion, kit-plan combinations, or referral eligibility inferred.","request_delay_seconds":delay,"checks":checks,"observations":rows,"stopped":stop}
        if args.previous:
            old=json.loads(args.previous.read_text(encoding="utf-8"));output["changes_vs_previous"]=comparison(old,output)
        version=output["generated_at"].replace("-","").replace(":","")
        out=args.out/f"starlink-marketing-prices-{version}.json";csvpath=out.with_suffix(".csv")
        with out.open("x",encoding="utf-8") as f:json.dump(output,f,indent=2,ensure_ascii=False);f.write("\n")
        with csvpath.open("x",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
        print(f"{len(checks)} attempted requests, {len(rows)} offer rows, stop={stop}; {out.name}")
        return 2 if stop else 0
    finally:lock.unlink()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--inventory",type=Path,default=Path(__file__).resolve().parents[1]/"data/starlink-market-availability.json")
    p.add_argument("--request-plan",type=Path);p.add_argument("--country",nargs="+");p.add_argument("--types",type=int,nargs="+",choices=list(TYPES),default=[1,8])
    p.add_argument("--start",type=int,default=0);p.add_argument("--max-requests",type=int,default=6)
    p.add_argument("--delay",type=float,default=10);p.add_argument("--out",type=Path,required=True);p.add_argument("--previous",type=Path)
    a=p.parse_args()
    if a.max_requests<1 or a.delay<10 or not math.isfinite(a.delay) or len(set(a.types))!=len(a.types):p.error("Require positive request limit, >=10s gap, unique types")
    return run(a)
if __name__=="__main__":raise SystemExit(main())
