"""Browser tests for real EPUB review, versioned handoff and failure recovery."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from figure_ledger.prior import template
try:
    from playwright.sync_api import Error as PlaywrightError, sync_playwright
except ImportError:
    sync_playwright=None

    class PlaywrightError(Exception):
        """Allow the optional browser gate to be tested without Playwright."""

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/"examples"


def browser_required():
    return any(os.getenv(k)=="1" for k in ("LANE_REQUIRE_BROWSER","ATLAS_REQUIRE_BROWSER"))


def launch_browser(chromium):
    executable=os.getenv("ATLAS_BROWSER_EXE") or None
    try:
        return chromium.launch(executable_path=executable)
    except PlaywrightError as exc:
        missing_default=str(exc).startswith("BrowserType.launch: Executable doesn't exist at ")
        if missing_default and not executable and not browser_required():
            raise unittest.SkipTest("Install optional Playwright Chromium to run browser acceptance") from exc
        raise


class ProofDesk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not sync_playwright:
            if browser_required():
                raise RuntimeError("Browser gate requires Playwright and Chromium")
            raise unittest.SkipTest("Install optional Playwright SDK to run browser acceptance")
        tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(tmp.cleanup);cls.path=Path(tmp.name)
        prior=template(EX/"before.epub")
        for r in prior["records"]:
            r["fields"]["alt"]={"status":"approved","note":"Previous field review."}
        cls.prior=cls.path/"test-prior.json"
        cls.prior.write_text(json.dumps(prior),"utf-8")
        cls.args=[sys.executable,"-m","figure_ledger","compare",str(EX/"before.epub"),str(EX/"after.epub"),"--prior",str(cls.prior)]
        subprocess.run([*cls.args,"--out",str(cls.path/"local")],cwd=ROOT,check=True,capture_output=True)
        cls.model=json.loads((cls.path/"local/ledger.json").read_bytes())
        pw=sync_playwright().start();cls.addClassCleanup(pw.stop)
        cls.b=launch_browser(pw.chromium)
        cls.addClassCleanup(cls.b.close)

    def setUp(self):
        self.ctx=self.b.new_context(offline=True,viewport={"width":1280,"height":860});self.addCleanup(self.ctx.close)
        self.p=self.ctx.new_page()
        self.errors=[];self.requests=[]
        self.p.on("pageerror",lambda e:self.errors.append(str(e)))
        self.p.on("console",lambda m:self.errors.append(m.text) if m.type=="error" else None)
        self.p.on("request",lambda r:self.requests.append(r.url))
        self.p.goto((self.path/"local/index.html").as_uri());self.p.locator(".row").first.wait_for()
        self.binding=self.model["binding"]

    def tearDown(self):
        self.assertEqual(self.errors,[])
        self.assertFalse(any(x.startswith(("http:","https:")) for x in self.requests))

    def select(self,r):
        self.p.locator('.row[data-id="'+r["id"]+'"]').click()

    def upload(self,doc):
        buf=doc.encode() if isinstance(doc,str) else json.dumps(doc).encode()
        self.p.locator("input[type=file]").set_input_files(dict(name="handoff.json",mimeType="application/json",buffer=buf))

    def test_figures_context_ambiguity_and_mobile(self):
        p=self.p
        self.assertEqual(p.locator(".plate img").count(),2)
        self.assertTrue(p.locator(".plate img").first.evaluate("img=>img.complete && img.naturalWidth>0"))
        self.assertNotEqual(*p.locator(".plate img").evaluate_all("imgs=>imgs.map(i=>i.src)"))
        p.locator(".more summary").first.click()
        self.assertIn("Resource SHA-256",p.locator(".paper").first.inner_text())
        p.locator("#state").select_option("ambiguous")
        self.assertIn("not one-to-one pairs",p.locator("#explain").inner_text())
        self.assertEqual(p.locator("#f-alt option[value=inherit]").count(),0)
        self.assertGreater(p.locator(".occ").count(),2)
        p.locator("#search").fill("q-no-such-title")
        self.assertEqual(p.locator(".row").count(),0)
        p.get_by_role("button",name="Reset filters").click()
        p.set_viewport_size(dict(width=375,height=740))
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        p.locator("#search").fill("transect")
        self.assertGreater(p.locator(".row").count(),0)

    def test_handoff_roundtrip_with_cli_and_revision_list(self):
        p=self.p
        changed=next(r for r in self.model["rows"] if "graphic" in r["flags"])
        self.select(changed)
        p.locator("#f-alt").select_option("reviewed")
        p.locator("#action").select_option("revise");p.locator("#note").fill("Confirm the raised float level.")
        p.locator("#save").click()
        self.assertIn("Revise",p.locator("#saved").inner_text())
        p.locator("#handoff").click()
        for name in ("Export revision list","Export decisions JSON"):
            with p.expect_download() as info:p.get_by_role("button",name=name).click()
            content=json.loads(Path(info.value.path()).read_bytes())
            if name.endswith("list"):
                self.assertEqual(content["revisions"][0]["row_id"],changed["id"])
        self.assertEqual(content["binding"],self.binding)
        dest=self.path/"decisions.json";dest.write_text(json.dumps(content),"utf-8")
        replay=self.path/"replay"
        subprocess.run([*self.args,"--out",str(replay),"--decisions",str(dest)],cwd=ROOT,check=True,capture_output=True)
        out=json.loads((replay/"ledger.json").read_bytes());row=next(x for x in out["rows"] if x["id"]==changed["id"])
        self.assertEqual(row["decision"]["fields"],{"alt":"reviewed"})
        p.locator("#close").click();p.locator("#clear").click();p.locator("#handoff").click()
        self.upload(content);p.get_by_role("button",name="Apply imported marks").click()
        self.assertIn("Restored 1",p.locator("#import-feedback").inner_text())
        p.locator("#close").click()
        self.assertEqual(p.locator("#note").input_value(),"Confirm the raised float level.")

    def test_old_reviews_carry_only_with_provenance(self):
        p=self.p
        eligible=next(r for r in self.model["rows"] if "alt" in r["carry"])
        self.select(eligible);p.locator("#prior summary").click()
        self.assertIn("Previous field review.",p.locator("#prior").inner_text())
        self.assertIn(self.binding["before_sha256"],p.locator("#prior").inner_text())
        p.locator("#f-alt").select_option("inherit");p.locator("#action").select_option("accept");p.locator("#save").click()
        self.select(next(r for r in self.model["rows"] if r["state"]=="changed"))
        self.assertEqual(p.locator("#f-alt option[value=inherit]").count(),0)
        p.locator("#review").select_option("accept")
        self.assertEqual(p.locator(".row").count(),1)

    def test_bad_import_atomic_and_recoverable(self):
        p=self.p
        first=self.model["rows"][0]
        p.locator("#action").select_option("defer");p.locator("#save").click();p.locator("#handoff").click()
        ok={"schema":1,"binding":self.binding,"decisions":[{"row_id":first["id"],"action":"defer","note":"New mark"}]}
        wrongs=[dict(ok,binding=dict(self.binding,after_sha256="0"*64)),dict(ok,binding={k:v for k,v in self.binding.items() if k!="prior_sha256"}),dict(ok,decisions=[ok["decisions"][0]]*2),dict(ok,decisions=[{"row_id":"missing","action":"accept"}]), '{"schema":1,'+json.dumps(ok)[1:]]
        for bad in wrongs:
            self.upload(bad);p.get_by_text("Rejected:",exact=False).wait_for()
            self.assertEqual(p.get_by_role("button",name="Apply imported marks").count(),0)
        self.upload(ok);p.get_by_role("button",name="Apply imported marks").click();p.locator("#close").click()
        self.assertIn("1marked",p.locator("#counters").inner_text().replace(" ",""))
