"""Produce the proof desk stills and real silent recording from the owned EPUB pair."""
import argparse
import base64
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def design(png):
    encoded=base64.b64encode(png.read_bytes()).decode("ascii")
    return """<!doctype html><meta charset=utf-8><style>*{box-sizing:border-box}body{margin:0;background:#f1eee7;color:#25303a;font:16px/1.4 "Segoe UI",Arial,sans-serif}main{position:relative;width:1280px;height:640px;overflow:hidden}header{position:absolute;left:46px;top:24px;right:46px;height:47px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #aaa6a2;font-size:17px}.tag{color:#823251;font-weight:650}.rule{letter-spacing:1.5px;font:14px Consolas,monospace}h1{position:absolute;left:42px;top:74px;margin:0;font:normal 85px/1 Georgia,serif;letter-spacing:-5px}h1 span{font:normal 32px Georgia,serif;letter-spacing:-1px;color:#933555}.heading{position:absolute;left:49px;top:175px;font-size:18px}.folio{position:absolute;left:46px;top:221px;width:807px;height:373px;padding:9px 13px;background:white;border:1px solid #bfb9b2;box-shadow:5px 6px #d1cdc4}.folio img{width:100%;height:100%;object-fit:contain}.copy{position:absolute;left:894px;right:50px;top:246px}.copy .red{font-size:16px;color:#913557;font-weight:650}.copy h2{font:normal 49px/1.04 Georgia,serif;letter-spacing:-2px;margin:12px 0 15px}.copy p{font-size:19px;color:#555a5d}.copy svg{width:74px;height:25px;margin-top:4px}.foot{position:absolute;bottom:17px;left:47px;right:46px;display:flex;justify-content:space-between;font-size:13px;color:#585c62}.righttop{position:absolute;right:47px;top:102px;display:flex;align-items:center;gap:10px;color:#704055;font-size:16px}.stamp{display:grid;place-content:center;width:39px;height:39px;border:2px solid #963e60;border-radius:50%;font:italic 28px Georgia}
    </style><main><header><span class=tag>Publication production / edition review</span><span class=rule>Tide Marks · Plate 02</span></header><h1>Figure Ledger <span>for EPUB</span></h1><div class=heading>A proof desk for reviewing figures across editions.</div><div class=righttop><span class=stamp>✓</span>Local, version-bound review</div><div class=folio><img alt="Actual facing proofs of the float figure" src="data:image/png;base64,"""+encoded+""""></div><div class=copy><div class=red>From the bundled field guide</div><h2>One float.<br>Two waterlines.</h2><p>The filename stayed the same. The picture changed. Does the earlier review still hold?</p><svg viewBox="0 0 74 25" fill=none stroke="#9c3a5d" stroke-width=2.4 stroke-linecap=round><path d="M3 18q24-15 65-8M16 21q18-9 42-8"/></svg></div><div class=foot><span>Actual workbench, using the original Tide Marks editions</span><span>Figure Ledger / field proof</span></div></main>"""


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path,required=True);cli.add_argument("--ffmpeg",default="ffmpeg")
    opts=cli.parse_args();out=opts.out.resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as t,sync_playwright() as pw:
        tmp=Path(t)
        subprocess.run([sys.executable,"-m","figure_ledger","compare","examples/before.epub","examples/after.epub",
                        "--prior","examples/prior-reviews.json","--out",str(tmp/"desk")],cwd=ROOT,check=True)
        uri=(tmp/"desk/index.html").as_uri()
        b=pw.chromium.launch(executable_path=os.getenv("ATLAS_BROWSER_EXE") or None)
        ctx=b.new_context(offline=True,viewport={"width":1440,"height":970},device_scale_factor=1)
        p=ctx.new_page();p.goto(uri);p.locator(".plate img").first.evaluate("i=>i.decode()")
        p.screenshot(path=out/"workbench.png")
        p.locator("#spread").screenshot(path=tmp/"spread.png")
        q=ctx.new_page();q.set_viewport_size({"width":1280,"height":640})
        q.set_content(design(tmp/"spread.png"));q.locator("img").evaluate("i=>i.decode()")
        q.screenshot(path=out/"cover.png");ctx.close()

        size={"width":1280,"height":850}
        ctx=b.new_context(offline=True,viewport=size,device_scale_factor=1,record_video_dir=tmp/"film",record_video_size=size)
        p=ctx.new_page();p.goto(uri);p.locator(".plate img").first.evaluate("i=>i.decode()")
        hold=lambda sec:p.wait_for_timeout(round(sec*1000))
        hold(2.3);p.locator(".paper").last.locator(".more summary").click();hold(2)
        p.locator(".row").filter(has_text="datum").click();hold(1.5)
        p.locator("#prior summary").click();hold(2);p.locator("#prior summary").click()
        p.locator("#f-alt").select_option("inherit");p.locator("#action").select_option("accept")
        p.locator("#note").press_sequentially("Keep the earlier datum-disc review.",delay=40);hold(.8)
        p.locator("#save").click();hold(1.2)
        p.locator("#state").select_option("ambiguous");hold(2.3)
        p.locator("#handoff").click();hold(1.7)
        with p.expect_download() as info:p.get_by_role("button",name="Export decisions JSON").click()
        dl=tmp/"owned-decisions.json";info.value.save_as(dl);hold(.8)
        p.locator("input[type=file]").set_input_files(dl);hold(1.5)
        p.get_by_role("button",name="Apply imported marks").click();hold(1.5)
        p.locator("#close").click();p.locator("#state").select_option("");p.locator(".row").filter(has_text="float").click()
        p.evaluate("window.scrollTo(0,0)");hold(1.5)
        video=p.video;ctx.close();raw=video.path()
        subprocess.run([opts.ffmpeg,"-hide_banner","-loglevel","error","-y","-i",str(raw),"-c:v","libx264",
                        "-crf","19","-pix_fmt","yuv420p","-movflags","+faststart","-map_metadata","-1",
                        "-an",str(out/"walkthrough.mp4")],check=True)
        b.close()

if __name__=="__main__":
    main()
