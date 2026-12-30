"""python3 -m unittest research/test_inventory_tool_collisions.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inventory_tool_collisions as C


class PairCounts(unittest.TestCase):
    def test_three_shared_functions_count_once(self):
        inv = {"a": ["browser_click", "browser_hover", "browser_navigate"], "b": ["click", "hover", "navigate_page"]}
        near = C.near_duplicates(inv)
        self.assertEqual(len(near[("a", "b")]), 3)
        self.assertEqual(C.count_pairs([near]), {("a", "b"): 1})

    def test_three_servers_give_three_pairs(self):
        near = C.near_duplicates({"a": ["browser_click"], "b": ["click"], "c": ["pw_click"]})
        self.assertEqual(C.count_pairs([near]), {("a", "b"): 1, ("a", "c"): 1, ("b", "c"): 1})

    def test_exact_collisions_count_once_per_pair(self):
        names, pairs = C.exact_collisions({"a": ["x", "y"], "b": ["x", "Y"], "c": ["x"]})
        self.assertEqual((sorted(names), pairs), (["x", "y"], {("a", "b"), ("a", "c"), ("b", "c")}))


class FunctionKey(unittest.TestCase):
    def near(self, x, y, same=None):
        return bool(C.near_duplicates({"a": [x], "b": [y]}, same))

    def test_unrelated_tools(self):
        for x, y in (("query", "browser_find"), ("brave_web_search", "browser_find"), ("puppeteer_navigate", "open_devtools"),
                     ("query", "brave_web_search")):
            self.assertFalse(self.near(x, y), (x, y))

    def test_same_function(self):
        for x, y in (("click", "browser_click"), ("search_docs", "query-docs"), ("browser_navigate", "navigate_page")):
            self.assertTrue(self.near(x, y), (x, y))

    def test_identical_names_are_not_near_duplicates(self):
        self.assertFalse(self.near("search_issues", "search_issues"))
        self.assertFalse(self.near("searchIssues", "search-issues"))

    def test_labels_filter(self):
        self.assertTrue(self.near("get_issue", "get_issues"))
        self.assertFalse(self.near("get_issue", "get_issues", same=set()))

    def test_wilson(self):
        self.assertEqual([round(x) for x in C.wilson(13, 33)], [25, 56])


if __name__ == "__main__":
    unittest.main()
