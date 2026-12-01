"""Offline EPUB reader/matcher and editorial lineage contract tests (stdlib)."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock
import zipfile

from figure_ledger import compare,apply_decisions,read_decisions,LedgerError
from figure_ledger.__main__ import main
from figure_ledger.prior import template


BASE=Path(__file__).resolve().parents[1]
C='urn:oasis:names:tc:opendocument:xmlns:container'
X='http://www.w3.org/1999/xhtml'
P='http://www.idpf.org/2007/opf'
def html(body,lang="en"):
    return f'<html xmlns="{X}" xml:lang="{lang}"><head><title>Original test</title></head><body><section><h1>The shelf</h1>{body}</section></body></html>'

def f(key="x",alt="Small mark",asset="art.png",cap="Mark"):
    return f'<figure id="{key}"><img src="{asset}" alt="{alt}"/><figcaption>{cap}</figcaption></figure>'

def writebook(path,body="",*,pages=None,art=b"fixture image bytes",extra=None):
    pages=pages or {"one.xhtml":html(body)}
    items=[("mimetype",b"application/epub+zip"),
           ("META-INF/container.xml",f'<container xmlns="{C}"><rootfiles><rootfile full-path="book.opf"/></rootfiles></container>'),
           ("book.opf",f'<package xmlns="{P}" version="3.0"><manifest>'+
             ''.join(f'<item id="c{i}" href="{p}" media-type="application/xhtml+xml"/>' for i,p in enumerate(pages))+
             '<item id="im" href="art.png" media-type="image/png"/></manifest><spine>'+
             ''.join(f'<itemref idref="c{i}"/>' for i in range(len(pages)))+'</spine></package>'),
           *pages.items(),("art.png",art),*(extra or {}).items()]
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_STORED) as z:
        for n,data in items:
            z.writestr(zipfile.ZipInfo(n,(2020,1,1,0,0,0)),data)

def dig(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def pack(r,decisions):
    return dict(schema=1,binding=r["binding"],decisions=decisions)


class Engine(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d=Path(self.tmp.name)
        self.a,self.b=self.d/"a.epub",self.d/"b.epub"
        writebook(self.a,f());writebook(self.b,f())
    def result(self,**opts):
        return compare(self.a,self.b,**opts)
    def seed(self):
        p=template(self.a)
        p["records"][0]["fields"]["alt"]={"status":"approved","note":"Prior copy review of the mark."}
        return p

    def test_matched_does_not_mean_previously_approved(self):
        r=self.result(); row=r["rows"][0]
        self.assertTrue(row["reviews"]["alt"]["eligible"])
        self.assertFalse(row["reviews"]["longdesc"]["eligible"])
        self.assertEqual((row["carry"],row["prior"],row["decision"]),({},[],None))
        self.assertEqual(row["state"],"unchanged")

    def test_bad_kind_or_bad_zip_clean_failure(self):
        self.b.write_bytes(b"not an epub")
        with self.assertRaises(LedgerError):self.result()
        with zipfile.ZipFile(self.b,"w") as z:z.writestr("t.txt","book")
        with self.assertRaisesRegex(LedgerError,"mimetype"):self.result()

    def test_zip_members_never_extracted(self):
        writebook(self.b,f(),extra={"../outside.txt":"harmless marker"})
        with self.assertRaisesRegex(LedgerError,"unsafe"):self.result()
        self.assertFalse((self.d/"outside.txt").exists())

    def test_xml_doctype_html_allowed_but_dtd_declarations_rejected(self):
        writebook(self.b,pages={"one.xhtml":"<!DOCTYPE html>"+html(f())})
        self.assertEqual(self.result()["summary"]["matched"],1)
        writebook(self.b,pages={"one.xhtml":"<!DOCTYPE html [<!ENTITY label 'mark'>]>"+html(f())})
        with self.assertRaisesRegex(LedgerError,"DTD"):self.result()

    def test_encrypted_container_rejected(self):
        writebook(self.b,f(),extra={"META-INF/encryption.xml":"<encrypted/>"})
        with self.assertRaisesRegex(LedgerError,"Encrypted"):self.result()

    def test_regular_files_only(self):
        self.b.unlink()
        try:self.b.symlink_to(self.a)
        except OSError:self.skipTest("Local policy prevents creating a symlink")
        with self.assertRaisesRegex(LedgerError,"non-linked"):self.result()

    def test_real_ambiguity_preserves_every_occurrence_without_order_pairing(self):
        text=f("",cap="Repeated")+f("",cap="Repeated")
        writebook(self.a,text);writebook(self.b,text)
        r=self.result();row=r["rows"][0]
        self.assertEqual((row["state"],len(row["before"]),len(row["after"])),("ambiguous",2,2))
        self.assertFalse(row["inherit"])

    def test_independently_positioned_same_graphic_roles(self):
        text=f("label",alt="Teaching diagram")+f("spacer",alt="")
        writebook(self.a,text);writebook(self.b,text)
        rows=self.result()["rows"]
        self.assertEqual([r["before"][0]["decorative"] for r in rows],[False,True])
        self.assertTrue(all(r["before"][0]["mixed_roles"] for r in rows))
        self.assertTrue(all(r["before"][0]["reuse_count"]==2 for r in rows))

    def test_unique_asset_with_different_explicit_anchors_stays_ambiguous(self):
        writebook(self.b,f("repurposed"))
        self.assertEqual(self.result()["rows"][0]["state"],"ambiguous")

    def test_move_join_uses_book_unique_anchor_not_spine_position(self):
        writebook(self.b,pages={"two.xhtml":html(f())})
        row=self.result()["rows"][0]
        self.assertEqual(row["basis"],"stable-id")
        self.assertIn("chapter",row["flags"])
        self.assertFalse(row["inherit"])

    def test_global_duplicate_ids_in_different_chapters_not_move_evidence(self):
        writebook(self.a,pages={"one.xhtml":html(f()),"two.xhtml":html(f())})
        writebook(self.b,pages={"three.xhtml":html(f()),"four.xhtml":html(f())})
        r=self.result()["rows"]
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]["state"],"ambiguous")

    def test_reversed_order_cannot_swap_roles(self):
        writebook(self.a,f("red","Red")+f("blue","Blue"))
        writebook(self.b,f("blue","Blue")+f("red","Red"))
        for row in self.result()["rows"]:
            self.assertEqual(row["before"][0]["element_id"],row["after"][0]["element_id"])
            self.assertIn("position",row["flags"])

    def test_distinguish_missing_empty_and_changed_roles(self):
        writebook(self.a,'<p>Text <img id="im" src="art.png"/></p>')
        writebook(self.b,'<p>Text <img id="im" src="art.png" alt="" role="presentation"/></p>')
        row=self.result()["rows"][0]
        self.assertIsNone(row["before"][0]["alt"])
        self.assertEqual(row["after"][0]["alt"],"")
        self.assertIn("decorative",row["flags"])

    def test_graphic_change_blocks_even_if_all_text_equal(self):
        writebook(self.b,f(),art=b"new image bytes")
        row=self.result()["rows"][0]
        self.assertEqual(row["flags"],["graphic"])
        self.assertTrue(all(not v["eligible"] for v in row["reviews"].values()))

    def test_context_caption_language_and_longdesc_changes_are_evidence(self):
        def body(label,text,cap):
            return '<p>'+text+'</p><figure id="x"><img src="art.png" aria-describedby="details" alt="X"/><figcaption>'+cap+'</figcaption></figure><p id="details">'+label+'</p>'
        writebook(self.a,pages={"one.xhtml":html(body("Two marks.","Prior context","Old caption"))})
        writebook(self.b,pages={"one.xhtml":html(body("Trois marques.","New context","New caption"),"fr")})
        row=self.result()["rows"][0]
        self.assertTrue({"language","longdesc","context","caption"}<=set(row["flags"]))
        self.assertEqual(row["after"][0]["longdesc"],"Trois marques.")

    def test_text_differences_beyond_preview_are_not_lost(self):
        prefix="a"*1600
        writebook(self.a,f(alt=prefix+"x"));writebook(self.b,f(alt=prefix+"y"))
        row=self.result()["rows"][0]
        self.assertEqual(row["before"][0]["alt"],row["after"][0]["alt"])
        self.assertIn("alt",row["flags"])

    def test_no_network_no_embedded_code_execution_no_archive_mutation(self):
        body='<script>noteOnly()</script><img id="remote" src="https://example.invalid/asset.png" alt="mark"/>'
        writebook(self.a,body);writebook(self.b,body)
        hashes=(dig(self.a),dig(self.b))
        with mock.patch("socket.socket",side_effect=AssertionError("network")),mock.patch("subprocess.Popen",side_effect=AssertionError("process")):
            r=self.result()
        self.assertEqual(hashes,(dig(self.a),dig(self.b)))
        self.assertIn("unavailable-resource",r["rows"][0]["before"][0]["blockers"])
        self.assertFalse(r["rows"][0]["inherit"])
        self.assertTrue(any("dynamic imagery" in w for w in r["warnings"]))

    def test_inline_vector_is_one_occurrence_and_not_inheritable(self):
        svg='<svg xmlns="http://www.w3.org/2000/svg" id="plot"><title>Schema</title><desc>One line.</desc><image href="art.png"/></svg>'
        writebook(self.a,svg);writebook(self.b,svg)
        r=self.result()
        self.assertEqual(r["summary"]["before_occurrences"],1)
        self.assertEqual(r["rows"][0]["before"][0]["longdesc"],"One line.")
        self.assertFalse(r["rows"][0]["inherit"])

    def test_prior_records_carried_only_from_approved_bound_source(self):
        seed=self.seed()
        r=self.result(prior=seed);row=r["rows"][0]
        self.assertEqual(row["carry"]["alt"]["source"]["edition_sha256"],dig(self.a))
        self.assertEqual(row["carry"]["alt"]["note"],"Prior copy review of the mark.")
        self.assertEqual(r["summary"]["carried_fields"],1)
        writebook(self.b,f(cap="New caption"))
        row=self.result(prior=seed)["rows"][0]
        self.assertEqual(row["carry"],{})
        self.assertEqual(row["prior"][0]["fields"]["alt"]["status"],"approved")

    def test_prior_version_locator_digest_and_duplicate_guard(self):
        for key,bad in [("edition_sha256","f"*64),("ordinal",123),("asset_sha256","a"*64)]:
            p=self.seed()
            if key=="edition_sha256":p[key]=bad
            else:p["records"][0][key]=bad
            with self.assertRaises(LedgerError):self.result(prior=p)
        p=self.seed();p["records"]*=2
        with self.assertRaises(LedgerError):self.result(prior=p)

    def test_decisions_atomic_replay_and_no_unsourced_inherit(self):
        r=self.result();rid=r["rows"][0]["id"];d=dict(row_id=rid,action="accept",fields={"alt":"inherit"})
        with self.assertRaisesRegex(LedgerError,"inheritance"):apply_decisions(r,pack(r,[d]))
        r=self.result(prior=self.seed())
        apply_decisions(r,pack(r,[d]))
        self.assertEqual(r["summary"]["decided"],1)
        self.assertEqual(r["rows"][0]["decision"]["fields"]["alt"],"inherit")
        old=copy.deepcopy(r)
        with self.assertRaises(LedgerError):apply_decisions(r,pack(r,[{**d,"fields":{"longdesc":"inherit"}}]))
        self.assertEqual(r,old)

    def test_handoff_rejects_swapped_publication_or_changed_prior_content(self):
        writebook(self.b,f(cap="Updated caption"))
        r=self.result(prior=self.seed());d=pack(r,[dict(row_id="F001",action="defer")])
        p=self.seed();p["records"][0]["fields"]["alt"]["note"]="Different old decision."
        with self.assertRaisesRegex(LedgerError,"binding"):self.result(prior=p,decisions=d)
        with self.assertRaisesRegex(LedgerError,"binding"):compare(self.b,self.a,decisions=d)

    def test_duplicate_json_and_notes(self):
        p=self.d/"edits.json";p.write_text('{"schema":1,"schema":1}',encoding="utf8")
        with self.assertRaisesRegex(LedgerError,"Duplicate"):read_decisions(p)
        r=self.result()
        for note in ["z"*1001,"null\0marker","\ud800"]:
            with self.assertRaisesRegex(LedgerError,"note"):apply_decisions(r,pack(r,[dict(row_id="F001",action="defer",note=note)]))

    def test_cli_failed_import_recovery_determinism_and_no_clobber(self):
        args=["compare",str(self.a),str(self.b),"--out",str(self.d/"review")]
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            orig=self.b.read_bytes();self.b.write_bytes(b"bad")
            self.assertEqual(main(args),2);self.assertFalse((self.d/"review").exists())
            self.b.write_bytes(orig);self.assertEqual(main(args),0)
            self.assertEqual(main(args),2)
            self.assertEqual(main(args[:-1]+[str(self.d/"review2")]),0)
            for n in ("ledger.json","index.html"):
                self.assertEqual(dig(self.d/"review"/n),dig(self.d/"review2"/n))

    def test_unreviewed_template_cli(self):
        p=self.d/"prior.json"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["prior-template",str(self.a),"--out",str(p)]),0)
        prior=json.loads(p.read_bytes())
        self.assertEqual(prior["edition_sha256"],dig(self.a))
        self.assertEqual(self.result(prior=prior)["summary"]["carried_fields"],0)


if __name__=="__main__":
    unittest.main()
