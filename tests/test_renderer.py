import unittest
import os
from sakura_bonsai.models import BonsaiState
from sakura_bonsai.renderer import BonsaiRenderer
from sakura_bonsai.animator import render_bonsai_png

class TestBonsaiRenderer(unittest.TestCase):

    def test_render_single_frame(self):
        state = BonsaiState(contrib=500, streak=30, season="spring", width=540, height=385, scale=1.0)
        renderer = BonsaiRenderer(state)
        frame = renderer.render_frame(0.0)
        self.assertEqual(frame.size, (540, 385))
        self.assertEqual(frame.mode, "RGBA")

    def test_render_png_export(self):
        state = BonsaiState(contrib=250, streak=15, season="summer", width=540, height=385, scale=1.0)
        out_png = "test_temp.png"
        try:
            res = render_bonsai_png(state, out_png)
            self.assertTrue(os.path.exists(res))
            self.assertGreater(os.path.getsize(res), 5000)
        finally:
            if os.path.exists(out_png):
                os.remove(out_png)

    def test_render_procedural_code_pack(self):
        state = BonsaiState(contrib=350, streak=45, pack="code", width=540, height=385, scale=1.0)
        renderer = BonsaiRenderer(state)
        frame = renderer.render_frame(0.5)
        self.assertEqual(frame.size, (540, 385))
        self.assertEqual(frame.mode, "RGBA")

if __name__ == "__main__":
    unittest.main()
