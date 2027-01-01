import unittest, json, tempfile, io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from collect_marketing_prices import extract, comparison, source, run, request_pairs
class MarketingTest(unittest.TestCase):
    def fixture(self,price=68000):
        return {"isAvailable":True,"isoCurrencyCode":"KRW","subscriptions":[{"name":"Residential 100 Mbps","customerFacingPrice":price,"adjustedPrice":price,"price":61818,"billingCadence":"OneMonth","isoCurrencyCode":"KRW","regionCode":"KR","productId":"do-not-publish","longDescription":"do not copy"}],"kits":[{"name":"Mini","customerFacingPrice":320000}],"dataBlocks":[]}
    def test_extract_and_privacy(self):
        check, rows=extract(self.fixture(),"KR",1,"2027-01-01T11:00:00Z")
        self.assertEqual(check["row_count"],2);self.assertEqual(rows[0]["customer_facing_price"],68000)
        self.assertNotIn("productId",rows[0]);self.assertNotIn("longDescription",rows[0]);self.assertIsNone(rows[0]["price_tax_exclusive"])
        self.assertEqual(rows[1]["kind"],"kit")
        self.assertEqual(rows[0]["source_url"],source("KR",1))
    def test_reject_invalid_region(self):
        p=self.fixture();p["subscriptions"][0]["regionCode"]="US"
        with self.assertRaises(ValueError):extract(p,"KR",1,"2027-01-01T11:00:00Z")
    def test_change_only_comparable(self):
        c,a=extract(self.fixture(),"KR",1,"2027-01-01T11:00:00Z")
        d,b=extract(self.fixture(69000),"KR",1,"2027-01-08T11:00:00Z")
        changes=comparison({"checks":[c],"observations":a},{"checks":[d],"observations":b})
        self.assertEqual(len(changes),1)
        self.assertEqual(comparison({"checks":[c],"observations":a},{"checks":[],"observations":[]}),[])
    def run_mocked(self,code,body,expect_continue):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); inventory=root/"inventory.json"; plan=root/"plan.json"
            inventory.write_text(json.dumps({"countries":[{"code":"KR","provider_map_status":"launched"}]}),encoding="utf-8")
            plan.write_text(json.dumps({"requests":[{"country":"KR","invitation_type":1},{"country":"KR","invitation_type":8}]}),encoding="utf-8")
            args=SimpleNamespace(inventory=inventory,request_plan=plan,country=None,start=0,types=[1,8],max_requests=2,out=root/"out",delay=10,previous=None)
            def response(url,data):
                r=MagicMock();r.__enter__.return_value=r;r.read.return_value=data;r.geturl.return_value=url;return r
            robots=response("https://starlink.com/robots.txt",b"User-agent: *\nCrawl-delay: 10\n")
            err=HTTPError(source("KR",1),code,"error",{},io.BytesIO(body))
            good=response(source("KR",8),json.dumps(self.fixture()).encode())
            opener=MagicMock();opener.open.side_effect=[robots,err,good]
            with patch("collect_marketing_prices.build_opener",return_value=opener),patch("collect_marketing_prices.time.sleep"),patch("collect_marketing_prices.tempfile.gettempdir",return_value=tmp):
                result=run(args)
            out=json.loads(next(args.out.glob("*.json")).read_text(encoding="utf-8"))
            calls=[a.args[0].full_url for a in opener.open.call_args_list]
            self.assertEqual(calls.count(source("KR",1)),1)
            self.assertEqual(out["checks"][0]["status"],f"http_{code}")
            self.assertNotIn("marketing_is_available",out["checks"][0])
            if expect_continue:
                self.assertEqual(result,0);self.assertEqual(out["checks"][1]["status"],"ok");self.assertEqual(calls.count(source("KR",8)),1)
            else:
                self.assertEqual(result,2);self.assertEqual(len(out["checks"]),1);self.assertNotIn(source("KR",8),calls)
    def test_422_unknown_continues_without_retry(self):
        self.run_mocked(422,b'{"message":"unprocessable country"}',True)
    def test_explicit_denial_and_throttle_stop(self):
        self.run_mocked(422,b"Access denied",False)
        for code in (403,429,500):self.run_mocked(code,b"error",False)
    def test_manifest_exact_scope(self):
        root=Path(__file__).resolve().parents[1]
        inv=json.loads((root/"data/starlink-market-availability.json").read_text(encoding="utf-8"))
        prior=json.loads((root/"data/starlink-marketing-prices-partial-20270101T120822Z.json").read_text(encoding="utf-8"))
        args=SimpleNamespace(request_plan=root/"data/starlink-marketing-continuation-plan-20270101.json",country=None,start=0,max_requests=169)
        pairs=request_pairs(inv,args);attempted={(r["country"],r["invitation_type"]) for r in prior["checks"]}
        self.assertEqual(len(pairs),169);self.assertEqual(pairs[0],("LB",8));self.assertFalse(set(pairs)&attempted)
if __name__=="__main__":unittest.main()
