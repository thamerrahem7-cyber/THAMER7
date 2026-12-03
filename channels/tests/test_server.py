import json, os, sys, tempfile, threading, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "server"))
import thamer7_server as srvmod
from http.server import ThreadingHTTPServer
from THAMER7.core.community import build_report, send_report, fetch
from THAMER7.core.lamedb import LameDB
import test_core

class ServerTest(unittest.TestCase):
    def test_consensus(self):
        d = tempfile.mkdtemp()
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), srvmod.make_handler(srvmod.Store(d)))
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        new = list(test_core.OLD); new[0] = (0x2B2C, test_core.NS | 0x2E3A, 0x0A00, 2, 25, u"Al Iraqiya", "IMN", 11938, 1)
        db = LameDB.from_text(test_core.make_lamedb(new))
        items = [{"old_key": (0x1B1D, 0x802, 2, test_core.NS), "new_key": (0x2B2C, 0x0A00, 2, test_core.NS | 0x2E3A)}]
        url = "http://127.0.0.1:%d" % port
        for i in range(2):
            send_report(url + "/report", build_report("box%d" % i, items, db))
        cdb = fetch(url + "/db.json", os.path.join(d, "c.json"))
        self.assertIsNone(cdb.lookup("Al Iraqiya"))  # only 2 reporters: not published yet
        send_report(url + "/report", build_report("box9", items, db))
        cdb = fetch(url + "/db.json", os.path.join(d, "c.json"))
        ch = cdb.lookup(u"العراقية", fuzzy=True)
        self.assertIsNotNone(ch)
        tp, svc = cdb.to_service(ch)
        self.assertEqual(svc.key, (0x2B2C, 0x0A00, 2, test_core.NS | 0x2E3A))
        self.assertEqual(tp.freq, 11938)
        httpd.shutdown()

if __name__ == "__main__":
    unittest.main()
