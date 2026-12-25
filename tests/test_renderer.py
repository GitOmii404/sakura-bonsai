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

    def test_spring_and_autumn_particles_stay_below_canopy_top(self):
        # Spring petals and autumn leaves must detach from grown branches, never above the canopy top.
        from PIL import Image
        for season in ("spring", "autumn"):
            state = BonsaiState(contrib=15, streak=15, season=season, festive=False)
            renderer = BonsaiRenderer(state)
            min_branch_y = min(40 + p[1] for p in renderer._get_grown_points())
            for t_norm in (0.0, 0.3, 0.7):
                part_canvas = Image.new("RGBA", (renderer.cw, renderer.ch), (0, 0, 0, 0))
                renderer._draw_particles(part_canvas, t_norm, 0.0)
                arr = np.array(part_canvas)
                # Leave 10px margin for petal/leaf polygon radius at detachment
                above = arr[: max(0, min_branch_y - 10), :, 3]
                self.assertEqual(int((above > 0).sum()), 0)

    def test_summer_mejiro_bird_family_renders_when_active(self):
        from PIL import Image
        active = BonsaiRenderer(BonsaiState(contrib=800, streak=60, inactive=0, season="summer"))
        inactive = BonsaiRenderer(BonsaiState(contrib=800, streak=60, inactive=8, season="summer"))
        c_act = Image.new("RGBA", (active.cw, active.ch), (0, 0, 0, 0))
        c_inact = Image.new("RGBA", (inactive.cw, inactive.ch), (0, 0, 0, 0))
        active._draw_seasonal_visitors(c_act, 0.25, 0.0)
        inactive._draw_seasonal_visitors(c_inact, 0.25, 0.0)
        arr_act = np.array(c_act)
        self.assertGreater(int((arr_act[:, :, 3] > 0).sum()), 0)
        self.assertGreater(int((arr_act[:, : active.cw // 2, 3] > 0).sum()), 0)
        self.assertGreater(int((arr_act[:, active.cw // 2 :, 3] > 0).sum()), 0)
        self.assertEqual(int((np.array(c_inact)[:, :, 3] > 0).sum()), 0)

    def test_summer_bird_loop_is_seamless_at_boundary(self):
        renderer = BonsaiRenderer(BonsaiState(contrib=900, streak=60, inactive=0, season="summer"))
        f0 = np.array(renderer.render_frame(0.0))
        f1 = np.array(renderer.render_frame(1.0))
        self.assertTrue(np.array_equal(f0, f1))

    def test_winter_santa_elves_and_gifts_render_seamlessly(self):
        from PIL import Image
        renderer = BonsaiRenderer(BonsaiState(contrib=900, streak=60, inactive=0, season="winter", festive=True))
        for mode in ("walk", "rope", "sleigh", "team", "grinch"):
            c0 = Image.new("RGBA", (renderer.cw, renderer.ch), (0, 0, 0, 0))
            c_mid = Image.new("RGBA", (renderer.cw, renderer.ch), (0, 0, 0, 0))
            renderer._draw_seasonal_visitors(c0, 0.0, 0.0, winter_mode=mode)
            renderer._draw_seasonal_visitors(c_mid, 0.22, 0.0, winter_mode=mode)
            arr0 = np.array(c0)
            arr_mid = np.array(c_mid)
            self.assertGreater(int((arr0[:, :, 3] > 0).sum()), 0)
            self.assertGreater(int((arr_mid[:, :, 3] > 0).sum()), int((arr0[:, :, 3] > 0).sum()))
        # Grinch mode steals 1 or 2 gifts after sneaking in, leaving fewer gifts at t_norm=0.80 while off-screen at 0.98
        c_before = Image.new("RGBA", (renderer.cw, renderer.ch), (0, 0, 0, 0))
        c_after = Image.new("RGBA", (renderer.cw, renderer.ch), (0, 0, 0, 0))
        renderer._draw_seasonal_visitors(c_before, 0.0, 0.0, winter_mode="grinch")
        renderer._draw_seasonal_visitors(c_after, 0.98, 0.0, winter_mode="grinch")
        self.assertLess(int((np.array(c_after)[:, :, 3] > 0).sum()), int((np.array(c_before)[:, :, 3] > 0).sum()))
        f0 = np.array(renderer.render_frame(0.0))
        f1 = np.array(renderer.render_frame(1.0))
        self.assertTrue(np.array_equal(f0, f1))

    def test_seasonal_ground_collection_renders_across_seasons(self):
        from PIL import Image
        for season in ("spring", "summer", "autumn", "winter"):
            renderer = BonsaiRenderer(BonsaiState(contrib=800, streak=50, inactive=0, season=season, festive=(season == "winter")))
            g_canvas = Image.new("RGBA", (renderer.cw, renderer.ch), (0, 0, 0, 0))
            renderer._draw_ground_season(g_canvas)
            arr = np.array(g_canvas)
            # Ground items must collect around/in front of pot on floor band y >= 705 without covering center pot body
            self.assertGreater(int((arr[705:755, :, 3] > 0).sum()), 250)
            self.assertGreater(int((arr[705:755, :340, 3] > 0).sum()), 30)
            self.assertGreater(int((arr[705:755, 740:, 3] > 0).sum()), 30)

    def test_spring_feb_mar_apr_visitors_and_ground_render(self):
        from PIL import Image
        renderer = BonsaiRenderer(BonsaiState(contrib=800, streak=45, inactive=0, season="spring", background="dark"))
        for spr_m in (2, 3, 4):
            g_c = Image.new("RGBA", (renderer.cw, renderer.ch), (0, 0, 0, 0))
            v_c = Image.new("RGBA", (renderer.cw, renderer.ch), (0, 0, 0, 0))
            renderer._draw_ground_season(g_c, spring_month=spr_m)
            renderer._draw_seasonal_visitors(v_c, 0.25, 0.0, spring_month=spr_m)
            self.assertGreater(int((np.array(g_c)[:, :, 3] > 0).sum()), 200)
            self.assertGreater(int((np.array(v_c)[:, :, 3] > 0).sum()), 50)
        # In March full bloom, 2 high-contrast butterflies stay strictly in the top crown section
        r_day = BonsaiRenderer(BonsaiState(contrib=800, streak=45, inactive=0, season="spring", background="light"))
        v_mar = Image.new("RGBA", (r_day.cw, r_day.ch), (0, 0, 0, 0))
        r_day._draw_seasonal_visitors(v_mar, 0.0, 0.0, spring_month=3)
        arr_m = np.array(v_mar)
        self.assertGreater(int((arr_m[:280, :, 3] > 0).sum()), 40)
        self.assertEqual(int((arr_m[350:, :, 3] > 0).sum()), 0)
        f0 = np.array(renderer.render_frame(0.0))
        f1 = np.array(renderer.render_frame(1.0))
        self.assertTrue(np.array_equal(f0, f1))

    def test_metrics_affect_all_seasons_and_limits(self):
        from PIL import Image
        for season in ("spring", "summer", "autumn", "winter"):
            low_c = np.array(BonsaiRenderer(BonsaiState(contrib=0, streak=0, inactive=0, season=season, festive=(season == "winter"))).render_frame(0.25))
            mid_c = np.array(BonsaiRenderer(BonsaiState(contrib=600, streak=45, inactive=0, season=season, festive=(season == "winter"))).render_frame(0.25))
            high_s = np.array(BonsaiRenderer(BonsaiState(contrib=1500, streak=200, inactive=0, season=season, festive=(season == "winter"))).render_frame(0.25))
            stale = np.array(BonsaiRenderer(BonsaiState(contrib=600, streak=45, inactive=12, season=season, festive=(season == "winter"))).render_frame(0.25))
            self.assertFalse(np.array_equal(low_c, mid_c))
            self.assertFalse(np.array_equal(mid_c, high_s))
            self.assertFalse(np.array_equal(mid_c, stale))

        # Continuous inactivity transitions across every tier (no plateaus or cliffs)
        for season in ("spring", "summer", "autumn", "winter"):
            prev = np.array(BonsaiRenderer(BonsaiState(contrib=700, streak=50, inactive=0, season=season, festive=(season == "winter"))).render_frame(0.25))
            for day in (2, 5, 8, 11, 14):
                cur = np.array(BonsaiRenderer(BonsaiState(contrib=700, streak=50, inactive=day, season=season, festive=(season == "winter"))).render_frame(0.25))
                self.assertFalse(np.array_equal(prev, cur), f"Expected visual transition in {season} at inactive={day}")
                prev = cur

        # Winter supports up to 200 festive fairy lights, illuminates active low-streak trees in holiday dates, and clears neglected gifts
        r200 = BonsaiRenderer(BonsaiState(contrib=1500, streak=200, inactive=0, season="winter", festive=True))
        self.assertEqual(len(r200.lights), 200)
        r_low_st = BonsaiRenderer(BonsaiState(contrib=200, streak=1, inactive=0, season="winter", festive=True))
        self.assertGreaterEqual(len(r_low_st.lights), 16)
        r_multi = BonsaiRenderer(BonsaiState(contrib=600, streak=10, inactive=0, season="winter", festive=True, frames=128))
        self.assertTrue(np.array_equal(np.array(r_multi.render_frame(0.0)), np.array(r_multi.render_frame(1.0))))
        r_seed = BonsaiRenderer(BonsaiState(contrib=5, streak=5, inactive=0, season="winter", festive=True))
        c_seed = Image.new("RGBA", (r_seed.cw, r_seed.ch), (0, 0, 0, 0))
        r_seed._draw_seasonal_visitors(c_seed, 0.25, 0.0)
        self.assertEqual(int((np.array(c_seed)[:, :, 3] > 0).sum()), 0)

        # At high inactivity (>= 10 days) in winter, Grinch steals ALL remaining gifts down to 0
        r_neglect = BonsaiRenderer(BonsaiState(contrib=600, streak=45, inactive=12, season="winter", festive=True))
        v_start = Image.new("RGBA", (r_neglect.cw, r_neglect.ch), (0, 0, 0, 0))
        v_end = Image.new("RGBA", (r_neglect.cw, r_neglect.ch), (0, 0, 0, 0))
        r_neglect._draw_seasonal_visitors(v_start, 0.0, 0.0)
        r_neglect._draw_seasonal_visitors(v_end, 0.98, 0.0)
        self.assertGreater(int((np.array(v_start)[:, :, 3] > 0).sum()), 0)
        self.assertEqual(int((np.array(v_end)[:, :, 3] > 0).sum()), 0)

if __name__ == "__main__":
    unittest.main()
