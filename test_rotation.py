import unittest
import rotation as rot


class KeyTest(unittest.TestCase):
    def test_tap_is_battle(self):
        k = rot.KeyInterpreter(0.3)
        self.assertIsNone(k.on_down("2", 0.0))
        self.assertEqual(k.on_up("2", 0.1), ("battle", 1))

    def test_hold_is_ultimate_without_release(self):
        k = rot.KeyInterpreter(0.3)
        k.on_down("3", 0.0)
        self.assertEqual(k.poll(0.2), [])
        self.assertIsNone(k.on_down("3", 0.25))  # auto-repeat ignored
        self.assertEqual(k.poll(0.31), [("ultimate", 2)])
        self.assertEqual(k.poll(0.5), [])
        self.assertIsNone(k.on_up("3", 0.6))

    def test_hold_detected_on_release_if_not_polled(self):
        k = rot.KeyInterpreter(0.3)
        k.on_down("1", 0.0)
        self.assertEqual(k.on_up("1", 0.4), ("ultimate", 0))

    def test_e_is_combo(self):
        k = rot.KeyInterpreter()
        self.assertEqual(k.on_down("E", 0), ("combo", None))
        self.assertIsNone(k.on_down("e", 0.05))
        k.on_up("e", 0.1)
        self.assertEqual(k.on_down("e", 0.2), ("combo", None))

    def test_other_keys_ignored(self):
        k = rot.KeyInterpreter()
        self.assertIsNone(k.on_down("w", 0))
        self.assertIsNone(k.on_up("w", 1))


class RotationTest(unittest.TestCase):
    def steps(self):
        return [{"slot": 0, "type": "battle"}, {"slot": 2, "type": "combo"},
                {"slot": 1, "type": "ultimate"}]

    def test_advance_only_on_match_and_loop(self):
        r = rot.Rotation(self.steps())
        self.assertFalse(r.apply(("battle", 1)))
        self.assertTrue(r.apply(("battle", 0)))
        self.assertTrue(r.apply(("combo", None)))
        self.assertFalse(r.apply(("battle", 1)))
        self.assertTrue(r.apply(("ultimate", 1)))
        self.assertEqual((r.index, r.cycle), (0, 2))

    def test_window_wraps(self):
        r = rot.Rotation(self.steps())
        r.index = 2
        self.assertEqual([s["slot"] for s in r.window(4)], [1, 0, 2, 1])
        r2 = rot.Rotation(self.steps(), loop=False)
        r2.index = 2
        self.assertEqual(len(r2.window(4)), 1)

    def test_back_and_reset(self):
        r = rot.Rotation(self.steps())
        r.back()
        self.assertEqual(r.index, 0)
        for a in [("battle", 0), ("combo", None), ("ultimate", 1)]:
            r.apply(a)
        r.back()
        self.assertEqual((r.index, r.cycle), (2, 1))
        r.reset()
        self.assertEqual((r.index, r.cycle), (0, 1))

    def test_key_hint(self):
        self.assertEqual(rot.key_hint({"slot": 1, "type": "battle"}), "2")
        self.assertEqual(rot.key_hint({"slot": 3, "type": "ultimate"}), "长按4")
        self.assertEqual(rot.key_hint({"slot": 0, "type": "combo"}), "E")
        self.assertEqual(rot.key_hint({"type": "light", "count": 3}), "轻击×3")

    def test_form_does_not_change_matching(self):
        r = rot.Rotation([{"slot": 1, "type": "combo"}, {"slot": 0, "type": "battle", "form": 2}])
        self.assertTrue(r.apply(("combo", None)))
        self.assertTrue(r.apply(("battle", 0)))

    def test_attacks_skipped_by_next_skill(self):
        steps = [{"slot": 0, "type": "battle"}, {"type": "light", "count": 3},
                 {"type": "heavy", "count": 1}, {"slot": 1, "type": "combo"}]
        r = rot.Rotation(steps)
        self.assertTrue(r.apply(("battle", 0)))
        self.assertEqual(r.index, 1)                 # 显示“轻击×3”
        self.assertFalse(r.apply(("battle", 2)))     # 按错不动
        self.assertEqual(r.index, 1)
        self.assertTrue(r.apply(("combo", None)))    # 按 E 跳过两个攻击提示
        self.assertEqual((r.index, r.cycle), (0, 2))

    def test_attacks_at_end_wrap_to_next_cycle(self):
        r = rot.Rotation([{"slot": 0, "type": "battle"}, {"type": "heavy", "count": 2}])
        r.apply(("battle", 0))
        self.assertEqual(r.index, 1)
        self.assertTrue(r.apply(("battle", 0)))      # 跳过末尾重击，接到下一轮第一步
        self.assertEqual((r.index, r.cycle), (1, 2))

    def test_migrate_heavy_tag_to_step(self):
        cfg = rot.migrate({"team": [{"name": "a"}], "rotation": [
            {"slot": 0, "type": "battle"}, {"slot": 0, "type": "combo", "heavy": True}]})
        self.assertEqual(cfg["rotations"][0]["steps"], [
            {"slot": 0, "type": "battle"}, {"type": "heavy", "count": 1}, {"slot": 0, "type": "combo"}])
        self.assertEqual(rot.migrate(cfg), cfg)

    def test_skill_image_dual(self):
        m = {"dual": True, "skills": {"battle": "a.png"}, "skills2": {"battle": "b.png"}}
        self.assertEqual(rot.skill_image(m, {"slot": 0, "type": "battle", "form": 2}), "b.png")
        self.assertEqual(rot.skill_image(m, {"slot": 0, "type": "battle"}), "a.png")
        m["dual"] = False
        self.assertEqual(rot.skill_image(m, {"slot": 0, "type": "battle", "form": 2}), "a.png")


class LostKeyUpTest(unittest.TestCase):
    def test_lost_up_after_ultimate(self):
        k = rot.KeyInterpreter(0.3)
        k.on_down("4", 0.0)
        self.assertEqual(k.poll(0.4), [("ultimate", 3)])
        # 松开事件丢了；几秒后再按 4
        self.assertIsNone(k.on_down("4", 5.0))
        self.assertEqual(k.poll(5.4), [("ultimate", 3)])

    def test_repeat_still_ignored(self):
        k = rot.KeyInterpreter(0.3)
        k.on_down("2", 0.0)
        for i in range(1, 30):
            k.on_down("2", 0.5 + i * 0.03)
        self.assertEqual(k.poll(0.4), [("ultimate", 1)])
        self.assertEqual(k.poll(2.0), [])

    def test_two_attacks_then_ultimate(self):
        steps = [{"slot": 0, "type": "combo"}, {"type": "heavy", "count": 1}, {"type": "heavy", "count": 1},
                 {"slot": 3, "type": "ultimate"}, {"slot": 0, "type": "battle"}]
        r = rot.Rotation(steps)
        r.index = 1
        self.assertTrue(r.apply(("ultimate", 3)))
        self.assertEqual(r.index, 4)


class AltUltimateTest(unittest.TestCase):
    def test_alt_number_is_ultimate(self):
        k = rot.KeyInterpreter(0.3)
        self.assertEqual(k.on_down("3", 0.0, alt=True), ("ultimate", 2))
        self.assertIsNone(k.on_up("3", 0.05))
        self.assertEqual(k.poll(1.0), [])
        k.on_down("3", 2.0)
        self.assertEqual(k.on_up("3", 2.05), ("battle", 2))


class LayoutTest(unittest.TestCase):
    def test_columns(self):
        B = {"slot": 0, "type": "battle"}
        C = {"slot": 1, "type": "combo"}
        U = {"slot": 2, "type": "ultimate"}
        H = {"type": "heavy", "count": 1}
        self.assertEqual(rot.columns([B, C, C, U, H, C, B]), [0, 1, 2, 3, 4, 5, 6])

    def test_groups_and_clean(self):
        steps = [{"slot": 0, "type": "battle", "gid": 1, "group": "开局"}, {"slot": 1, "type": "combo", "gid": 1, "group": "开局"},
                 {"slot": 2, "type": "battle"}, {"type": "heavy", "count": 2, "gid": 2, "group": "爆发"}]
        clean = rot.clean_steps(steps)
        self.assertEqual(clean, steps)
        self.assertEqual(rot.groups(clean), [(0, 1, "开局"), (3, 3, "爆发")])


if __name__ == "__main__":
    unittest.main()
