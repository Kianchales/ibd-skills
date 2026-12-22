#!/usr/bin/env python3
"""--host-gate：让旧 deliver_gate 的结论与 DSH 投行插件 Host DOCX 门禁同源。

旧十项检查不覆盖字体可用性 / run 内分页等 Host gate 规则。本测试锁定：
缺字体变体在 --host-gate 下必须 FAIL（不能再用旧 PASS 冒充可交付），
M2 正例在 --host-gate 下必须 PASS，缺模块时 fail-closed。
测试素材来自外部项目目录（可用 IBD_HOST_GATE_FIXTURES 指向），缺素材则 SKIP。
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, ".."))
GATE = os.path.join(SCRIPTS, "deliver_gate.py")
FIXTURES = os.environ.get("IBD_HOST_GATE_FIXTURES", "")


def run_from(script, args):
    p = subprocess.run(
        [sys.executable, script] + args, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def gate_json(args):
    rc, out = run_from(GATE, args + ["--json"])
    lines = [line for line in out.splitlines() if line.strip()]
    return rc, json.loads(lines[-1])


@unittest.skipUnless(
    os.path.exists(os.path.join(FIXTURES, "H04_variant_missing_font.docx")),
    "外部 H04 夹具目录不可用",
)
class TestHostGateBridge(unittest.TestCase):
    def test_missing_font_variant_fails_with_host_gate(self):
        path = os.path.join(FIXTURES, "H04_variant_missing_font.docx")
        rc, payload = gate_json(["--docx", path, "--host-gate"])
        self.assertEqual(rc, 1, payload)
        self.assertEqual(payload["verdict"], "FAIL")
        item = next(i for i in payload["items"] if i["gate"] == "Host DOCX门禁")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("DOCX_FONT_UNAVAILABLE", item["detail"])
        self.assertTrue(any("DOCX_FONT_UNAVAILABLE" in x.get("msg", "") for x in payload["issues"]))

    def test_m2_positive_passes_host_gate(self):
        path = os.path.join(FIXTURES, "H04_M2_正例.docx")
        rc, payload = gate_json(["--docx", path, "--host-gate"])
        self.assertEqual(rc, 0, payload)
        self.assertEqual(payload["verdict"], "PASS")
        item = next(i for i in payload["items"] if i["gate"] == "Host DOCX门禁")
        self.assertEqual(item["status"], "PASS")

    def test_missing_module_fails_closed(self):
        path = os.path.join(FIXTURES, "H04_M2_正例.docx")
        rc, payload = gate_json(
            ["--docx", path, "--host-gate",
             "--host-gate-module", os.path.join(FIXTURES, "no-such-gate-module.mjs")])
        self.assertEqual(rc, 1, payload)
        self.assertEqual(payload["verdict"], "FAIL")
        item = next(i for i in payload["items"] if i["gate"] == "Host DOCX门禁")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("IBD_HOST_GATE_MODULE_MISSING", item["detail"])

    def test_old_invocation_remains_backward_compatible(self):
        path = os.path.join(FIXTURES, "H04_variant_missing_font.docx")
        rc, payload = gate_json(["--docx", path])
        self.assertEqual(rc, 0, payload)   # legacy behavior unchanged; not authoritative
        self.assertFalse(any(i["gate"] == "Host DOCX门禁" for i in payload["items"]))


if __name__ == "__main__":
    unittest.main()
