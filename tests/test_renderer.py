import unittest
import os
import numpy as np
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

    def test_all_four_seasons_render(self):
        for season in ("spring", "summer", "autumn", "winter"):
            state = BonsaiState(contrib=600, streak=45, season=season, festive=(season == "winter"))
            frame = BonsaiRenderer(state).render_frame(0.25)
            self.assertEqual(frame.size, (1080, 770))
            self.assertGreater(np.array(frame)[:, :, 3].sum(), 0)

    def test_contribution_trunk_growth_masking(self):
        seedling = np.array(BonsaiRenderer(BonsaiState(contrib=15, streak=10, season="spring")).render_frame(0.0))
        mature = np.array(BonsaiRenderer(BonsaiState(contrib=1200, streak=10, season="spring")).render_frame(0.0))
        # Mature tree must have significantly more opaque pixels than Seedling
        self.assertGreater((mature[:, :, 3] > 20).sum(), (seedling[:, :, 3] > 20).sum())

    def test_pot_themes_produce_distinct_renders(self):
        tokoname = np.array(BonsaiRenderer(BonsaiState(theme="Tokoname", season="spring")).render_frame(0.0))
        natural = np.array(BonsaiRenderer(BonsaiState(theme="Natural", season="spring")).render_frame(0.0))
        dark = np.array(BonsaiRenderer(BonsaiState(theme="Dark", season="spring")).render_frame(0.0))
        self.assertFalse(np.array_equal(tokoname, natural))
        self.assertFalse(np.array_equal(tokoname, dark))
        self.assertFalse(np.array_equal(natural, dark))

    def test_languages_affect_render_deterministically(self):
        py_state = BonsaiState(season="spring", languages={"Python": 70.0, "Rust": 30.0})
        js_state = BonsaiState(season="spring", languages={"JavaScript": 60.0, "Go": 40.0})
        f_py_1 = np.array(BonsaiRenderer(py_state).render_frame(0.0))
        f_py_2 = np.array(BonsaiRenderer(py_state).render_frame(0.0))
        f_js = np.array(BonsaiRenderer(js_state).render_frame(0.0))
        self.assertTrue(np.array_equal(f_py_1, f_py_2))
        self.assertFalse(np.array_equal(f_py_1, f_js))

    def test_inactivity_causes_visible_droop_and_wilt(self):
        healthy = np.array(BonsaiRenderer(BonsaiState(contrib=800, streak=45, inactive=0, season="spring")).render_frame(0.0))
        drooping = np.array(BonsaiRenderer(BonsaiState(contrib=800, streak=45, inactive=12, season="spring")).render_frame(0.0))
        self.assertFalse(np.array_equal(healthy, drooping))

if __name__ == "__main__":
    unittest.main()
