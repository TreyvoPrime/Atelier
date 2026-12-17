import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from studio import vision

def finding(**overrides):
    result = {"category":"clipping","observation":"Visible intersection",
              "severity":"medium","region":[100,200,300,400],
              "confidence":0.8,"suggestion":"Review contact area"}
    result.update(overrides)
    return result

def response(**overrides):
    result = {"description":"Rendered scene","findings":[finding()],"limitations":[]}
    result.update(overrides)
    return result

class VisionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def image(self, name, color, size=(64,32)):
        path = self.root / name
        Image.new("RGBA",size,color).save(path)
        return path

    def test_black_frame(self):
        p = self.image("black.png",(0,0,0,255))
        r = vision.inspect(p)
        self.assertEqual(r["pixel_analysis"]["metrics"]["near_black_fraction"],1)
        self.assertTrue(r["pixel_analysis"]["advisories"])
        self.assertEqual(r["semantic_status"],"not_requested")

    def test_white_frame(self):
        p = self.image("white.png",(255,255,255,255))
        self.assertEqual(vision.inspect(p)["pixel_analysis"]["metrics"]["near_white_fraction"],1)

    def test_transparency_abstains(self):
        p = self.image("clear.png",(0,0,0,0))
        r = vision.inspect(p)
        self.assertEqual(r["source"]["nonopaque_fraction"],1)
        self.assertIn("withheld",r["pixel_analysis"]["advisories"][0])

    def test_resize_preserves_aspect(self):
        p = self.image("large.png",(20,40,80,255),(512,256))
        im, meta = vision.load_image(p,128)
        self.assertEqual(im.size,(128,64))
        self.assertEqual(meta["original_size"],[512,256])
        self.assertEqual(len(meta["sha256"]),64)

    def test_semantic_receives_two_actual_images(self):
        a = self.image("candidate.png",(255,0,0,255))
        b = self.image("reference.png",(0,255,0,255))
        with patch.object(vision,"infer",return_value=response()) as infer:
            r = vision.inspect(a,reference=b,model="test-model",intent="test")
        images, model, intent = infer.call_args.args
        self.assertEqual(images[0].getpixel((0,0)),(255,0,0))
        self.assertEqual(images[1].getpixel((0,0)),(0,255,0))
        self.assertEqual(model,"test-model")
        self.assertEqual(intent,"test")
        self.assertEqual(r["semantic_status"],"completed_unverified")
        self.assertEqual(r["production_approval"],"human_review_required")

    def test_model_failure_is_explicit(self):
        p = self.image("scene.png",(50,80,100,255))
        with patch.object(vision,"infer",side_effect=OSError("offline")):
            r = vision.inspect(p,model="test-model")
        self.assertEqual(r["semantic_status"],"failed")
        self.assertIsNone(r["semantic"])
        self.assertTrue(r["error"])

    def test_schema_accepts_valid_findings(self):
        self.assertEqual(vision.validate(response()),response())
        self.assertEqual(vision.validate(response(findings=[]))["findings"],[])

    def test_schema_rejects_invalid_regions_and_confidence(self):
        for kwargs in ({"region":[500,0,20,30]}, {"region":[0,0,2000,20]},
                       {"confidence":float("nan")},{"confidence":True},
                       {"category":"unrecognized"},{"observation":""}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                vision.validate(response(findings=[finding(**kwargs)]))

    def test_report_roundtrip(self):
        p = self.image("scene.png",(50,80,100,255))
        report = vision.inspect(p)
        path = self.root / "reports" / "vision.json"
        vision.write_report(path,report)
        self.assertEqual(json.loads(path.read_text()),report)
        self.assertFalse(list(path.parent.glob(".vision-*")))

    def test_inference_sends_base64_pixels_and_schema(self):
        import base64
        import io
        payload_result = {"message":{"content":json.dumps(response())}}
        class Reply(io.BytesIO):
            pass
        with patch.object(vision.urllib.request,"build_opener") as builder:
            builder.return_value.open.return_value = Reply(json.dumps(payload_result).encode())
            r = vision.infer([Image.new("RGB",(10,10),(10,20,30))],"test-model","intent")
        request = builder.return_value.open.call_args.args[0]
        body = json.loads(request.data)
        pixels = Image.open(io.BytesIO(base64.b64decode(body["messages"][0]["images"][0])))
        self.assertEqual(pixels.getpixel((0,0)),(10,20,30))
        self.assertEqual(body["format"],vision.SCHEMA)
        self.assertEqual(r,response())

if __name__ == "__main__":
    unittest.main()
