import http.client
from contextlib import closing
from html.parser import HTMLParser
import json
import tempfile
import threading
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from commercial_local_server import Server
from commercial_registry import connect

class LocalPanelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "commercial-local-test.sqlite"
        with closing(connect(self.path)):
            pass
        self.server = Server(("127.0.0.1",0),self.path,"TEST_TOKEN_NEVER_USE_IN_PRODUCTION")
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def request(self,method,path,body=None,token=True,extra=None):
        port=self.server.server_port
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
        headers={"Host":f"127.0.0.1:{port}"}
        if token: headers["Authorization"]="Bearer TEST_TOKEN_NEVER_USE_IN_PRODUCTION"
        if body is not None: headers["Content-Type"]="application/json"
        if extra: headers.update(extra)
        conn.request(method,path,body=json.dumps(body) if body is not None else None,headers=headers)
        result=conn.getresponse()
        status=result.status
        raw=result.read()
        conn.close()
        if path=="/" and status==200: return status,raw.decode()
        return status,json.loads(raw.decode())

    def test_ui_is_local_and_requires_token_for_data(self):
        status,html=self.request("GET","/",token=False)
        self.assertEqual(status,200)
        self.assertIn('lang="es-MX"',html)
        self.assertIn('role="status"',html)
        status,_=self.request("GET","/api/opportunities",token=False)
        self.assertEqual(status,401)
        status,_=self.request("GET","/api/report",extra={"Host":"attack.example"})
        self.assertEqual(status,403)
        status,_=self.request("GET","/api/report",extra={"Origin":"https://attack.example"})
        self.assertEqual(status,403)

    def test_creating_contact_does_not_create_sale(self):
        status,data=self.request("POST","/api/opportunities",
                                 {"origin":"whatsapp","service":"optimizacion-windows"})
        self.assertEqual(status,201)
        oid=data["id"]
        status,summary=self.request("GET","/api/report")
        self.assertEqual(status,200)
        self.assertEqual(summary["nuevo"]["count"],1)
        self.assertEqual(summary["total_paid_mxn"],"0.00")
        status,_=self.request("PATCH","/api/opportunities/"+oid,
                              {"status":"ganado","quoted":"299","paid":"299"})
        self.assertEqual(status,400)
        for status_name,quoted,paid in [
            ("contactado",None,None),("cotizado","299.00",None),("ganado",None,"299.00")
        ]:
            status,result=self.request("PATCH","/api/opportunities/"+oid,
                 {"status":status_name,"quoted":quoted,"paid":paid})
            self.assertEqual(status,200,result)
        status,summary=self.request("GET","/api/report")
        self.assertEqual(summary["total_paid_mxn"],"299.00")
        status,rows=self.request("GET","/api/opportunities")
        self.assertEqual(rows["items"][0]["status"],"ganado")

    def test_no_extra_fields_or_personal_data(self):
        status,_=self.request("POST","/api/opportunities",
          {"origin":"whatsapp","service":"reparacion-pc","phone":"123"})
        self.assertEqual(status,400)

    def test_accessibility_labels_and_announced_feedback(self):
        class FormChecker(HTMLParser):
            def __init__(self):
                super().__init__()
                self.ids = set()
                self.inputs = []
                self.labels = set()
                self.status = False
                self.lang = False

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if a.get("id"):
                    self.ids.add(a["id"])
                if tag == "html":
                    self.lang = a.get("lang") == "es-MX"
                if tag in ("input", "select") and a.get("id"):
                    self.inputs.append(a["id"])
                if tag == "label":
                    self.labels.add(a.get("for"))
                if a.get("role") == "status" and a.get("aria-live") == "polite":
                    self.status = True

        status, html = self.request("GET", "/", token=False)
        self.assertEqual(status, 200)
        parsed = FormChecker()
        parsed.feed(html)
        self.assertTrue(parsed.lang)
        self.assertTrue(parsed.status)
        self.assertTrue(set(parsed.inputs).issubset(parsed.labels))
        self.assertEqual(len(parsed.ids), len(set(parsed.ids)))
        self.assertNotIn("localStorage", html)
        self.assertNotIn("sessionStorage", html)

    def test_api_rejects_wrong_credentials_and_invalid_amounts(self):
        status,_ = self.request("POST", "/api/opportunities",
                                {"origin":"whatsapp","service":"ssd"}, token=False)
        self.assertEqual(status, 401)
        status,_ = self.request("POST", "/api/opportunities",
                                {"origin":"whatsapp","service":"ssd"}, extra={"Origin":"https://evil.test"})
        self.assertEqual(status, 403)
        status, created = self.request("POST", "/api/opportunities",
                                      {"origin":"whatsapp","service":"ssd"})
        self.assertEqual(status, 201)
        oid=created["id"]
        status,_=self.request("PATCH","/api/opportunities/"+oid,
             {"status":"contactado","quoted":"-1","paid":None})
        self.assertEqual(status,400)
        status, report=self.request("GET","/api/report")
        self.assertEqual(report["contactado"]["count"],0)
        self.assertEqual(report["nuevo"]["count"],1)

if __name__=="__main__":
    unittest.main()
