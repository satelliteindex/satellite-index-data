import unittest
from collect_marketing_prices import extract, comparison, source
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
if __name__=="__main__":unittest.main()
