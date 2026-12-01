from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import unittest

from figure_ledger import compare

SAMPLES=Path(__file__).resolve().parents[1]/"examples"
def load(file):
    spec=importlib.util.spec_from_file_location("example_"+file,SAMPLES/(file+".py"))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
oracle,books,negatives=(load(x) for x in ("verify_books","build_books","make_controls"))

class SampleBooks(unittest.TestCase):
    def test_independent_oracle_and_byte_reproduction(self):
        oracle.verify(SAMPLES)
        with TemporaryDirectory() as tmp:
            for label,rev in (("before.epub",False),("after.epub",True)):
                dst=Path(tmp)/label
                books.write(dst,rev)
                self.assertEqual(dst.read_bytes(),(SAMPLES/label).read_bytes())
                with self.assertRaises(FileExistsError): books.write(dst,rev)
            oracle.verify(Path(tmp))

    def test_occurrences_against_fixture_oracle(self):
        a,b=oracle.verify(SAMPLES)
        m=compare(SAMPLES/"before.epub",SAMPLES/"after.epub")
        self.assertEqual({k:m["summary"][k] for k in ("before_occurrences","after_occurrences","matched","changed","unchanged","ambiguous","added","removed")},
                         dict(before_occurrences=9,after_occurrences=9,matched=6,changed=5,unchanged=1,ambiguous=1,added=1,removed=1))
        rows={r["after"][0]["element_id"]:r for r in m["rows"] if r["after"]}
        self.assertEqual(rows["datum"]["flags"],[])
        self.assertEqual(set(rows["float"]["flags"]),{"graphic"})
        self.assertEqual(set(rows["scale"]["flags"]),{"caption","alt","language","context","longdesc"})
        self.assertEqual(set(rows["transect"]["flags"]),{"chapter","context","position"})
        for k in ("datum","float","scale","transect","badge-guide","badge-divider"):
            aa,bb=rows[k]["before"][0],rows[k]["after"][0]
            for x,y in ((aa,a[k]),(bb,b[k])):
                self.assertEqual(x["asset_sha256"],y["art"])
                self.assertEqual(x["lang"],y["lang"])
                self.assertEqual(x["longdesc"],y["desc"])
        amb=next(x for x in m["rows"] if x["state"]=="ambiguous")
        self.assertEqual((len(amb["before"]),len(amb["after"])),(2,2))
        self.assertFalse(amb["inherit"])
        self.assertTrue(rows["badge-divider"]["after"][0]["decorative"])
        self.assertFalse(rows["badge-guide"]["after"][0]["decorative"])

    def test_negative_controls_missing_attribute_and_dangling_description(self):
        with TemporaryDirectory() as tmp:
            out=negatives.controls(Path(tmp)/"controls")
            reference=SAMPLES/"after.epub"
            for filename,id in (("missing-alt","badge-divider"),("unresolved-description","scale")):
                report=compare(reference,out/(filename+".epub"))
                row=next(r for r in report["rows"] if r["after"] and r["after"][0]["element_id"]==id)
                old,new=row["before"][0],row["after"][0]
                self.assertFalse(row["inherit"])
                if filename=="missing-alt":
                    self.assertEqual(old["alt"],"")
                    self.assertIsNone(new["alt"])
                    self.assertFalse(new["decorative"])
                    self.assertIn("alt",row["flags"])
                else:
                    self.assertTrue(old["longdesc"])
                    self.assertFalse(new["longdesc"])
                    self.assertIn("unresolved-description",new["blockers"])
                    self.assertIn("evidence-gap",row["flags"])
