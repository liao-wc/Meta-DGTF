"""仿真台自身的判据（并入 SA 测试套件）。

跑法：
    python -m unittest dgtf_super_agent.sim.tests_sim -v
覆盖四件事：确定性、场景隔离、判据有牙、端口可还原。
"""
from __future__ import annotations

import unittest

from .dsh import FakeDSH
from .llm import LLMFactory
from .clock import VirtualClock
from .ports import bind, reset_sa_caches
from .scenario import (ANSWER_SCRIPTS, build_answer_matrix, build_routing_matrix,
                       run_case)


class TestSimHarness(unittest.TestCase):
    def test_determinism_same_digests(self):
        cases = build_routing_matrix((1, 2))[:24] + build_answer_matrix((1,))
        first = [run_case(c)["trace"].digest() for c in cases]
        second = [run_case(c)["trace"].digest() for c in cases]
        self.assertEqual(first, second, "同 seed 两次跑出的决策轨迹不一致")

    def test_cache_isolated_between_cases(self):
        import dgtf_super_agent.src.route_kernel as rk
        cases = build_answer_matrix((1,))
        for c in cases:
            run_case(c)
            self.assertEqual(len(rk._ANSWER_CACHE), 0, "场景结束后答案缓存没清空")
            self.assertEqual(len(rk._FP_CACHE), 0, "场景结束后指纹缓存没清空")

    def test_mutation_has_teeth(self):
        import dgtf_super_agent.src.route_kernel as rk
        cases = build_routing_matrix((1,))[:24]
        orig = rk._needs_fallback
        killed = 0
        try:
            rk._needs_fallback = lambda snap: False
            for c in cases:
                if not run_case(c)["ok"]:
                    killed += 1
        finally:
            rk._needs_fallback = orig
        self.assertGreater(killed, 0, "变异体没被杀死 ⇒ 断言没有牙")

    def test_bad_llm_not_returned_as_answer(self):
        cases = [c for c in build_answer_matrix((1,)) if c.fault == "malformed_then_ok"]
        self.assertTrue(cases, "矩阵里没有 malformed 用例")
        for c in cases:
            r = run_case(c)
            self.assertTrue(r["ok"], "坏 JSON 用例应通过（不得把 JSON 当答案）: " + str(r["detail"]))

    def test_dsh_down_does_not_block_answer(self):
        cases = [c for c in build_answer_matrix((1,))
                 if c.fault == "ok" and c.dsh_state == "down"]
        for c in cases:
            r = run_case(c)
            self.assertTrue(r["ok"], "问答路径不该依赖 DSH: " + str(r["detail"]))

    def test_ports_restored_after_bind(self):
        import dgtf_super_agent.src.dsh_client as dsh_mod
        import dgtf_super_agent.src.llm as llm_mod
        orig_avail = dsh_mod.available
        orig_llm = llm_mod.OpenAICompatibleClient
        with bind(LLMFactory(ANSWER_SCRIPTS["ok"]), FakeDSH("up"), VirtualClock()):
            self.assertIsNot(dsh_mod.available, orig_avail, "绑定没生效")
        self.assertIs(dsh_mod.available, orig_avail, "退出后 DSH 端口没还原")
        self.assertIs(llm_mod.OpenAICompatibleClient, orig_llm, "退出后 LLM 端口没还原")


class TestAutonomyLoop(unittest.TestCase):
    def test_loop_matrix_all_green(self):
        from .scenarios_autonomy import build_loop_matrix, run_loop_case
        bad = [c.cid for c in build_loop_matrix() if not run_loop_case(c)["ok"]]
        self.assertEqual(bad, [], "自主循环矩阵有红：%s" % bad)

    def _env(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        from unittest import mock
        import tempfile
        from pathlib import Path
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        patches = [
            mock.patch.object(drv, "STORE_PATH", base / "missions.json"),
            mock.patch.object(drv, "EVENTS_PATH", base / "events.jsonl"),
            mock.patch.object(drv, "LEGACY_PATH", base / "latest.json"),
        ]
        for x in patches:
            x.start()
            self.addCleanup(x.stop)
        drv._LATEST_ID["id"] = ""
        return drv

    def _mk(self, drv, goal, mid, **kw):
        from dgtf_super_agent.src import autonomy_loop as loop
        st = loop.new_state(goal, **kw)
        st["mission_id"] = mid
        st["status"] = loop.STATUS_RUNNING
        st["rounds_day"] = drv._today()
        drv.save_state(st)
        return st

    def test_tick_reaches_budget(self):
        from dgtf_super_agent.src import autonomy_loop as loop
        drv = self._env()
        self._mk(drv, "tick 测试", "m1", max_steps=2)
        drv._tick_once(drv.step_fake, lambda: True, now=1.0, mid="m1")
        st = drv._tick_once(drv.step_fake, lambda: True, now=2.0, mid="m1")
        self.assertEqual(st["status"], loop.STATUS_DONE)
        self.assertEqual(st["stop_reason"], "budget_steps")
        self.assertEqual(st["step"], 2)

    def test_tick_waits_when_env_down(self):
        from dgtf_super_agent.src import autonomy_loop as loop
        drv = self._env()
        self._mk(drv, "env 测试", "m2", max_steps=2)
        st = drv._tick_once(drv.step_fake, lambda: False, now=1.0, mid="m2")
        self.assertEqual(st["status"], loop.STATUS_WAITING)
        self.assertEqual(st["step"], 0, "环境不可用时不该消耗步数")

    def test_stop_keeps_terminal_state(self):
        from dgtf_super_agent.src import autonomy_loop as loop
        drv = self._env()
        st = self._mk(drv, "stop 测试", "m3", max_steps=1)
        st["status"] = loop.STATUS_DONE
        st["stop_reason"] = "budget_steps"
        drv.save_state(st)
        r = drv.stop("m3")
        self.assertEqual(drv.load_state("m3")["status"], loop.STATUS_DONE)
        self.assertEqual(r.get("note"), "already_terminal")

    def test_multi_task_isolation(self):
        from dgtf_super_agent.src import autonomy_loop as loop
        drv = self._env()
        self._mk(drv, "任务甲", "a1", max_steps=1)
        self._mk(drv, "任务乙", "b1", max_steps=2)
        for i in range(3):
            drv._tick_all(drv.step_fake, lambda: True, now=float(i + 1))
        a = drv.load_state("a1")
        b = drv.load_state("b1")
        self.assertEqual(a["status"], loop.STATUS_DONE)
        self.assertEqual(b["status"], loop.STATUS_DONE)
        self.assertEqual(a["step"], 1)
        self.assertEqual(b["step"], 2)
        self.assertEqual(len(drv.list_missions()), 2)

    def test_recurring_rearm_and_daily_cap(self):
        from dgtf_super_agent.src import autonomy_loop as loop
        drv = self._env()
        st = self._mk(drv, "长期任务", "r1", max_steps=1)
        st.update({"recurring": True, "interval_s": 10.0, "daily_cap": 1,
                   "rounds_today": 0})
        drv.save_state(st)
        st = drv._tick_once(drv.step_fake, lambda: True, now=100.0, mid="r1")
        self.assertEqual(st["status"], loop.STATUS_DONE, "cap=1 时第一轮走完即收口")
        self.assertEqual(st["stop_reason"], "daily_cap")

        st2 = self._mk(drv, "长期任务2", "r2", max_steps=1)
        st2.update({"recurring": True, "interval_s": 10.0, "daily_cap": 0,
                    "rounds_today": 0})
        drv.save_state(st2)
        st2 = drv._tick_once(drv.step_fake, lambda: True, now=100.0, mid="r2")
        self.assertEqual(st2["status"], loop.STATUS_WAITING, "长期任务应重新武装")
        self.assertEqual(st2["stop_reason"], "recurring_rearm")
        self.assertGreaterEqual(float(st2.get("next_run_at") or 0), 110.0)
        st2 = drv._tick_once(drv.step_fake, lambda: True, now=111.0, mid="r2")
        # 第二轮走完后会再次重新武装（step 归零），所以用 rounds_today 与 history 判定"真的跑了"
        self.assertEqual(int(st2.get("rounds_today") or 0), 2, "到点后应真的跑完第二轮")
        self.assertEqual(st2["status"], loop.STATUS_WAITING)
        self.assertGreaterEqual(len([h for h in st2.get("history") or []
                                     if h.get("action") == "continue"]), 2)


class TestExecutorPort(unittest.TestCase):
    def test_pick_by_permission(self):
        from dgtf_super_agent.src import executor_port as ep
        self.assertEqual(ep.pick({"dry_run": True}).name, "dry_run")
        self.assertEqual(ep.pick({"permission": ep.READ_ONLY}).name, "mission")
        self.assertEqual(ep.pick({}).name, "mission", "缺省必须是最小权限")

    def test_workspace_write_falls_back_when_model_down(self):
        from unittest import mock
        from dgtf_super_agent.src import executor_port as ep
        with mock.patch.object(ep, "probe_local_model", create=True) as _p:
            pass
        with mock.patch("dgtf_super_agent.src.autonomy_driver.probe_local_model",
                        return_value=False),                 mock.patch.object(ep.DSHExecutor, "available", return_value=False),                 mock.patch.object(ep.RemoteExecutor, "available", return_value=False):
            ex = ep.pick({"permission": ep.WORKSPACE_WRITE})
        self.assertEqual(ex.name, "mission", "模型不可用时应退回只读")
        self.assertTrue(getattr(ex, "_fallback_note", ""), "降级必须留痕")

    def test_workspace_write_picks_autonomous_when_model_up(self):
        from unittest import mock
        from dgtf_super_agent.src import executor_port as ep
        with mock.patch("dgtf_super_agent.src.autonomy_driver.probe_local_model",
                        return_value=True),                 mock.patch.object(ep.DSHExecutor, "available", return_value=False),                 mock.patch.object(ep.RemoteExecutor, "available", return_value=False):
            ex = ep.pick({"permission": ep.WORKSPACE_WRITE})
        self.assertEqual(ex.name, "autonomous")

    def test_start_refuses_write_without_allow(self):
        from unittest import mock
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import executor_port as ep
        import tempfile
        from pathlib import Path
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        with mock.patch.object(drv, "STORE_PATH", base / "m.json"),                 mock.patch.object(drv, "EVENTS_PATH", base / "e.jsonl"),                 mock.patch.object(drv, "LEGACY_PATH", base / "l.json"):
            r = drv.start("写权限测试", permission=ep.WORKSPACE_WRITE)
        self.assertFalse(r.get("ok"))
        self.assertIn("allow_write", str(r.get("error")))

    def test_dry_run_step_ok(self):
        from dgtf_super_agent.src import executor_port as ep
        r = ep.run_step({"dry_run": True})
        self.assertTrue(r.ok and r.progress)


class TestActionTemplates(unittest.TestCase):
    def _tmp(self):
        import tempfile
        from pathlib import Path as P
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return P(tmp.name)

    def test_builtin_present(self):
        from dgtf_super_agent.src import autonomy_templates as tp
        root = self._tmp()
        names = [x["name"] for x in tp.list_all(root)]
        self.assertIn("tmp_probe", names)
        self.assertTrue(all(x["builtin"] for x in tp.list_all(root)))

    def test_save_list_delete_roundtrip(self):
        from dgtf_super_agent.src import autonomy_templates as tp
        root = self._tmp()
        r = tp.save(root, "mine", {"actions": [{"op": "mkdir", "path": "tmp"}],
                                   "permission": "workspace-write", "allow_write": True,
                                   "title": "我的模板"})
        self.assertTrue(r["ok"])
        row = tp.get(root, "mine")
        self.assertEqual(row["title"], "我的模板")
        self.assertFalse([x for x in tp.list_all(root) if x["name"] == "mine"][0]["builtin"])
        d = tp.delete(root, "mine")
        self.assertTrue(d["ok"])
        self.assertEqual(tp.get(root, "mine"), {})

    def test_builtin_cannot_delete(self):
        from dgtf_super_agent.src import autonomy_templates as tp
        root = self._tmp()
        r = tp.delete(root, "tmp_probe")
        self.assertFalse(r["ok"])
        self.assertIn("内置", r["error"])

    def test_expand_placeholders(self):
        from dgtf_super_agent.src import autonomy_templates as tp
        acts = tp.expand([{"op": "append_file", "path": "dgtf_memory/notes/a.md",
                           "content": "{{date}} {{goal}}"}], {"goal": "目标X"})
        self.assertIn("目标X", acts[0]["content"])
        self.assertNotIn("{{date}}", acts[0]["content"])

    def test_template_preview_passes_validation(self):
        from dgtf_super_agent.src import autonomy_templates as tp
        from dgtf_super_agent.src import executor_port as ep
        root = self._tmp()
        row = tp.get(root, "tmp_probe")
        acts = tp.expand(row["actions"], {})
        for a in acts:
            ok, why = ep.validate_action(a)
            self.assertTrue(ok, "%s 被拒：%s" % (a, why))


class TestActionExecutor(unittest.TestCase):
    def test_validate_rejects_danger(self):
        from dgtf_super_agent.src import executor_port as ep
        bad = [
            {"op": "write_file", "path": "../escape.txt", "content": "x"},
            {"op": "write_file", "path": "/abs.txt", "content": "x"},
            {"op": "write_file", "path": "C:/win.txt", "content": "x"},
            {"op": "write_file", "path": "docs/a.txt", "content": "x"},
            {"op": "rm_rf", "path": "tmp/a", "content": ""},
            {"op": "write_file", "path": "tmp/big.txt", "content": "x" * 70000},
        ]
        for a in bad:
            ok, why = ep.validate_action(a)
            self.assertFalse(ok, "应拒绝：%s" % a)
            self.assertTrue(why)

    def test_validate_accepts_whitelisted(self):
        from dgtf_super_agent.src import executor_port as ep
        for a in ({"op": "write_file", "path": "tmp/a.txt", "content": "hi"},
                  {"op": "append_file", "path": "tmp/a.txt", "content": "more"},
                  {"op": "mkdir", "path": "tmp/sub"},
                  {"op": "write_file", "path": "dgtf_memory/probe.json", "content": "{}"}):
            ok, why = ep.validate_action(a)
            self.assertTrue(ok, "应允许：%s（%s）" % (a, why))

    def test_edit_requires_unique_match(self):
        from dgtf_super_agent.src import executor_port as ep
        import tempfile
        from pathlib import Path as P
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        f = P(tmp.name) / "tmp"
        f.mkdir()
        (f / "a.txt").write_text("A A", encoding="utf-8")
        ok, note = ep.apply_action(tmp.name, {"op": "edit_file", "path": "tmp/a.txt",
                                             "old": "A", "new": "B"})
        self.assertFalse(ok, "命中两次必须拒绝")
        self.assertIn("2", note)
        ok2, _ = ep.apply_action(tmp.name, {"op": "edit_file", "path": "tmp/a.txt",
                                            "old": "AA", "new": "B"})
        self.assertFalse(ok2, "命中零次必须拒绝")
        (f / "b.txt").write_text("UNIQUE", encoding="utf-8")
        ok3, _ = ep.apply_action(tmp.name, {"op": "edit_file", "path": "tmp/b.txt",
                                            "old": "UNIQUE", "new": "DONE"})
        self.assertTrue(ok3)
        self.assertEqual((f / "b.txt").read_text(encoding="utf-8"), "DONE")

    def test_copy_and_soft_delete(self):
        from dgtf_super_agent.src import executor_port as ep
        import tempfile
        from pathlib import Path as P
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        (P(tmp.name) / "tmp").mkdir()
        (P(tmp.name) / "tmp" / "a.txt").write_text("X", encoding="utf-8")
        ok, _ = ep.apply_action(tmp.name, {"op": "copy_file", "src": "tmp/a.txt",
                                           "path": "tmp/b.txt"})
        self.assertTrue(ok)
        self.assertEqual((P(tmp.name) / "tmp" / "b.txt").read_text(encoding="utf-8"), "X")
        ok2, note = ep.apply_action(tmp.name, {"op": "delete_file", "path": "tmp/a.txt"})
        self.assertTrue(ok2, note)
        self.assertFalse((P(tmp.name) / "tmp" / "a.txt").exists())
        trash = list((P(tmp.name) / "dgtf_memory" / "trash").glob("*a.txt"))
        self.assertTrue(trash, "应移入 trash 而不是硬删")

    def test_preview_reports_without_writing(self):
        from dgtf_super_agent.src import executor_port as ep
        import tempfile
        from pathlib import Path as P
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        items = ep.preview_actions(tmp.name, [
            {"op": "write_file", "path": "tmp/new.txt", "content": "abc"},
            {"op": "edit_file", "path": "tmp/new.txt", "old": "a", "new": "b"}])
        self.assertTrue(items[0]["ok"], items[0])
        self.assertTrue(items[1]["ok"], "链式动作在模拟里应判为可行：%s" % items[1])
        self.assertFalse((P(tmp.name) / "tmp" / "new.txt").exists(), "预览不得落盘")

    def test_preview_edit_hit_count(self):
        from dgtf_super_agent.src import executor_port as ep
        import tempfile
        from pathlib import Path as P
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        (P(tmp.name) / "tmp").mkdir()
        (P(tmp.name) / "tmp" / "a.txt").write_text("X X", encoding="utf-8")
        items = ep.preview_actions(tmp.name, [{"op": "edit_file", "path": "tmp/a.txt",
                                               "old": "X", "new": "Y"}])
        self.assertFalse(items[0]["ok"])
        self.assertIn("命中 2 次", items[0]["effect"])

    def test_trash_cleanup_by_age(self):
        from dgtf_super_agent.src import executor_port as ep
        import tempfile, os, time
        from pathlib import Path as P
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        trash = P(tmp.name) / "dgtf_memory" / "trash"
        trash.mkdir(parents=True)
        old = trash / "old.txt"
        old.write_text("x", encoding="utf-8")
        past = time.time() - 40 * 86400
        os.utime(old, (past, past))
        new = trash / "new.txt"
        new.write_text("y", encoding="utf-8")
        removed = ep.cleanup_trash(tmp.name, keep_days=14)
        self.assertEqual(removed, 1)
        self.assertFalse(old.exists())
        self.assertTrue(new.exists())

    def test_run_step_writes_file(self):
        from dgtf_super_agent.src import executor_port as ep
        import tempfile
        from pathlib import Path as P
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        st = {"actions": [{"op": "mkdir", "path": "tmp/x"},
                          {"op": "write_file", "path": "tmp/x/a.txt", "content": "HELLO"}],
              "step": 0, "root": tmp.name, "permission": "workspace-write"}
        r1 = ep.run_step(st)
        self.assertTrue(r1.ok, r1.note)
        st["step"] = 1
        r2 = ep.run_step(st)
        self.assertTrue(r2.ok, r2.note)
        f = P(tmp.name) / "tmp" / "x" / "a.txt"
        self.assertTrue(f.is_file())
        self.assertEqual(f.read_text(encoding="utf-8"), "HELLO")
        st["step"] = 2
        r3 = ep.run_step(st)
        self.assertTrue(r3.ok, "动作跑完后应报无更多动作")


class TestRunCmd(unittest.TestCase):
    """run_cmd 的四重约束：白名单 / 超时杀进程 / 输出截断 / 固定工作目录 + 最小环境。

    真实执行的用例一律用 `sys.executable` 的绝对路径拼命令：不依赖 PATH，
    也顺便证明白名单是按"程序名 basename"匹配（python.exe → python）。
    """

    def _tmp(self):
        import tempfile
        from pathlib import Path as P
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return P(tmp.name)

    def _py(self, *args):
        import sys
        return '"%s" %s' % (sys.executable.replace("\\", "/"), " ".join(args))

    # ── 1. 白名单 ──────────────────────────────────────────────────
    def test_whitelist_accepts(self):
        from dgtf_super_agent.src import executor_port as ep
        for a in ({"op": "run_cmd", "cmd": "python -m py_compile dgtf_app/server.py"},
                  {"op": "run_cmd", "cmd": "git status --short"},
                  {"op": "run_cmd", "cmd": "git diff --stat"},
                  {"op": "run_cmd", "cmd": "python --version"},
                  {"op": "run_cmd", "argv": ["node", "--check", "x.js"]}):
            ok, why = ep.validate_action(a)
            self.assertTrue(ok, "应允许：%s（%s）" % (a, why))

    def test_whitelist_rejects(self):
        from dgtf_super_agent.src import executor_port as ep
        bad = [
            "rm -rf /", "del /s /q dgtf_memory", "format c:", "rd /s /q tmp",
            "curl http://example.com", "wget x", "cmd /c dir",
            "power" + "shell -c dir", "bash -lc ls", "sh -c id",
            'python -c "print(1)"', "python -m pip install x",
            "python -m http.server", "git push origin main", "git -c a=b status",
            "git log --output=x.txt", "git log -Onotepad.exe",
            "git diff --no-index a b", "node -e 1", "npm test",
            "git status; rm -rf /", "git status && del x", "git status | more",
            "git status > out.txt", "git status $(id)",
        ]
        for c in bad:
            ok, why = ep.validate_action({"op": "run_cmd", "cmd": c})
            self.assertFalse(ok, "应拒绝：%s" % c)
            self.assertTrue(why, "拒绝必须带原因：%s" % c)

    def test_rules_self_consistent(self):
        """白名单里的每一条都得自己过得了，且不得与禁用名单冲突（判据有牙）。"""
        from dgtf_super_agent.src import executor_port as ep
        for name, prefix, desc in ep.CMD_RULES:
            self.assertTrue(desc, "%s 缺说明" % name)
            self.assertNotIn(name, ep.CMD_DENY_PROGS,
                             "程序同时出现在白名单与禁用名单：%s" % name)
            ok, why = ep.validate_action({"op": "run_cmd", "argv": [name] + list(prefix)})
            self.assertTrue(ok, "白名单规则自己过不了：%s %s（%s）" % (name, prefix, why))

    def test_check_paths_rejects_escape(self):
        """白名单挡程序，挡不住参数路径越界 —— 执行侧必须再拦一次。"""
        from dgtf_super_agent.src import executor_port as ep
        root = str(self._tmp())
        for argv in (["python", "-m", "py_compile", "../escape.py"],
                     ["python", "-m", "py_compile", "/etc/passwd"],
                     ["python", "-m", "py_compile", "C:/Windows/win.ini"],
                     ["git", "log", "-1", "../../outside"]):
            okp, why = ep.check_paths(root, argv)
            self.assertFalse(okp, "应拒绝：%s" % argv)
            self.assertTrue(why)
        okp, why = ep.check_paths(root, ["python", "-m", "py_compile", "dgtf_app/server.py"])
        self.assertTrue(okp, why)

        # 接线判据：run_cmd 必须**真的**调用 check_paths。
        # 这里用一个工作区外**真实存在**的文件 —— 若 check_paths 没接上，
        # py_compile 会真的成功（rc=0），这条就红；光断言"返回 False"抓不住。
        import tempfile
        from pathlib import Path as P
        outside = P(tempfile.mkdtemp(prefix="outside_")) / "o.py"
        outside.write_text("x = 1\n", encoding="utf-8")
        ok_r, why_r = ep.run_cmd(root, {"op": "run_cmd",
                                        "cmd": self._py("-m", "py_compile",
                                                        outside.as_posix())})
        self.assertFalse(ok_r, "工作区外路径被放行了 —— check_paths 没接进 run_cmd")
        self.assertIn("绝对路径", why_r)

    # ── 2. 超时杀进程 ──────────────────────────────────────────────
    def test_timeout_kills_process(self):
        """心跳文件法：命令永不自己退出，只看"超时后还写不写"。

        不用固定 deadline 判，是因为 taskkill 自身在这台机器上要约 0.4s，
        固定睡眠很容易变成"看谁先到"，判据会假绿或假红。
        """
        import sys
        import time
        from dgtf_super_agent.src import executor_port as ep
        root = self._tmp()
        beat = root / "beat.txt"
        code = ("import sys,time\n"
                "f=open(sys.argv[1],'a')\n"
                "while True:\n"
                "    f.write('x'); f.flush(); time.sleep(0.1)\n")
        t0 = time.time()
        r = ep.run_argv(str(root), [sys.executable, "-c", code, str(beat)], timeout_s=0.4)
        cost = time.time() - t0
        self.assertTrue(r["timed_out"], r)
        self.assertFalse(r["ok"])
        self.assertLess(cost, 3.0, "超时必须返回，不能等一个永不退出的命令（实际 %.2fs）" % cost)
        self.assertTrue(beat.exists(), "命令在超时前应该已经跑起来了")
        n1 = len(beat.read_text(encoding="utf-8"))
        self.assertGreater(n1, 0)
        time.sleep(1.0)
        n2 = len(beat.read_text(encoding="utf-8"))
        self.assertEqual(n1, n2, "超时后还在写 == 进程没被杀掉（%d -> %d）" % (n1, n2))

    # ── 3. 输出截断 ────────────────────────────────────────────────
    def test_output_truncated(self):
        import sys
        from dgtf_super_agent.src import executor_port as ep
        code = "print('HEAD' + 'x'*20000 + 'TAIL')"
        r = ep.run_argv(str(self._tmp()), [sys.executable, "-c", code], timeout_s=30)
        self.assertTrue(r["ok"], r)
        self.assertLessEqual(len(r["stdout"]), ep.CMD_OUT_LIMIT + 40)
        self.assertIn("已省略", r["stdout"])
        self.assertTrue(r["stdout"].startswith("HEAD"), "头部要留着（第一个错在这）")
        self.assertIn("TAIL", r["stdout"], "尾部要留着（最后结论在这）")
        self.assertGreater(r["dropped"], 10000)

    def test_truncate_pure(self):
        from dgtf_super_agent.src import executor_port as ep
        self.assertEqual(ep._truncate("short", 1000), ("short", 0))
        out, dropped = ep._truncate("A" * 5000 + "B" * 5000, 1000)
        self.assertGreater(dropped, 8000)
        self.assertLessEqual(len(out), 1000 + 40, "截断后不能反而变长")
        self.assertIn("已省略", out)

    # ── 4. 固定工作目录 + 最小环境 ─────────────────────────────────
    def test_cwd_is_workspace_root(self):
        import sys
        from dgtf_super_agent.src import executor_port as ep
        root = self._tmp()
        code = "import os;print(os.getcwd())"
        r = ep.run_argv(str(root), [sys.executable, "-c", code], timeout_s=30)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["stdout"].strip().replace("\\", "/").lower(),
                         str(root.resolve()).replace("\\", "/").lower())

    def test_env_whitelist_hides_secrets(self):
        import os
        import sys
        from dgtf_super_agent.src import executor_port as ep
        key = "Super_Agent_API_KEY"
        os.environ[key] = "SECRET_SHOULD_NOT_LEAK"
        self.addCleanup(lambda: os.environ.pop(key, None))
        self.assertNotIn(key, ep.build_env(), "最小环境不得包含密钥变量")
        code = "import os;print(os.getenv('Super_Agent_API_KEY','MISSING'))"
        r = ep.run_argv(str(self._tmp()), [sys.executable, "-c", code], timeout_s=30)
        self.assertIn("MISSING", r["stdout"], "子进程不该看见密钥")
        self.assertNotIn("SECRET_SHOULD_NOT_LEAK", r["output"])

    # ── 接线：动作 → 执行器 → 输出 ─────────────────────────────────
    def test_nonzero_returncode_is_failure(self):
        from dgtf_super_agent.src import executor_port as ep
        det = {}
        ok, note = ep.apply_action(
            str(self._tmp()),
            {"op": "run_cmd", "cmd": self._py("-m", "py_compile", "no_such_file_xyz.py")},
            detail=det)
        self.assertFalse(ok, note)
        self.assertNotEqual(det.get("rc"), 0)
        self.assertIn("退出码", note)

    def test_run_step_exposes_output(self):
        from dgtf_super_agent.src import executor_port as ep
        st = {"actions": [{"op": "run_cmd", "cmd": self._py("--version")}],
              "step": 0, "root": str(self._tmp())}
        r = ep.run_step(st)
        self.assertTrue(r.ok, r.note)
        self.assertIn("Python", r.output, "命令输出必须经 StepResult.output 透出来")

    def test_preview_does_not_execute(self):
        """预览只校验不执行；用"真跑会留 __pycache__"来给这条判据装牙。"""
        from dgtf_super_agent.src import executor_port as ep
        root = self._tmp()
        (root / "a.py").write_text("x = 1\n", encoding="utf-8")
        act = {"op": "run_cmd", "cmd": self._py("-m", "py_compile", "a.py")}
        items = ep.preview_actions(str(root), [act])
        self.assertTrue(items[0]["ok"], items[0])
        self.assertIn("预览不执行", items[0]["effect"])
        self.assertFalse((root / "__pycache__").exists(), "预览不得真的执行命令")
        ok, note = ep.apply_action(str(root), act)
        self.assertTrue(ok, note)
        self.assertTrue((root / "__pycache__").exists(),
                        "真跑必须留下 __pycache__ —— 否则上一条判据是空的")


if __name__ == "__main__":
    reset_sa_caches()
    unittest.main()
