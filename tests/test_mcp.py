import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import mcp  # noqa: E402


class Instance:
    def __init__(self):
        self.calls = []

    def require(self):
        pass

    def read(self, *args):
        self.calls.append(args)
        return {"status": 200, "body": {"decision": "allow"}}


class McpTest(unittest.TestCase):
    def test_only_reads_are_offered(self):
        tools = mcp.answer(Instance(), {"id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["list_issues", "read_issue", "read_file"])

    def test_each_tool_maps_to_one_read(self):
        instance = Instance()
        target = {"task": "t", "repository_id": 1}
        for name, extra in (("list_issues", {}), ("read_issue", {"number": 2}), ("read_file", {"path": "a"})):
            self.assertFalse(mcp.call(instance, name, {**target, **extra})[1])
        self.assertEqual(instance.calls, [("t", 1, None, True, None), ("t", 1, None, False, 2),
                                          ("t", 1, "a", False, None)])

    def test_anything_else_reaches_nothing(self):
        instance = Instance()
        target = {"task": "t", "repository_id": 1}
        for name, arguments in (("grant", target), ("list_issues", {**target, "extra": 1}),
                                ("list_issues", {"task": "t", "repository_id": True}),
                                ("read_file", {**target, "path": ""}), ("read_issue", target),
                                ("list_issues", None)):
            self.assertTrue(mcp.call(instance, name, arguments)[1], (name, arguments))
        self.assertEqual(instance.calls, [])


if __name__ == "__main__":
    unittest.main()
