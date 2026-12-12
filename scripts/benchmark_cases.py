"""Public tasks and private scoring data for a small paired pilot. Do not give this file to workers."""

# Each check is (arguments, expected value). Give workers only the contract and a flawed implementation.
CODE = {
    "chunks": (
        "bug", "Return the number of size-wide pages needed for n items (n >= 0, size > 0, integers).",
        "def solve(n, size):\n    return n // size\n",
        [([0, 4], 0), ([8, 4], 2), ([1009, 10], 101), ([1, 8], 1), ([10**20 + 1, 10], 10**19 + 1)]),
    "labels": (
        "bug", "Trim strings, drop blanks and deduplicate by Unicode casefold, preserving first spelling and order.",
        "def solve(labels):\n    return sorted(set(s.strip() for s in labels))\n",
        [([[]], []), ([[" B ", "a", "b", ""]], ["B", "a"]), ([["ß", "SS", "  "]], ["ß"])]),
    "paths": (
        "bug", "Remove one exact prefix from the start of a string, preserving all other characters.",
        "def solve(path, prefix):\n    return path.lstrip(prefix)\n",
        [(["abab", "ab"], "ab"), (["ba", "ab"], "ba"), (["/a", ""], "/a"), (["", "/"], "")]),
    "windows": (
        "bug", "Return whether two half-open integer intervals [a,b) and [c,d) overlap. Empty intervals never overlap.",
        "def solve(a, b, c, d):\n    return a <= d and c <= b\n",
        [([1, 2, 2, 3], False), ([2, 2, 0, 4], False), ([-3, 1, 0, 2], True), ([4, 5, 1, 2], False)]),
    "first": (
        "length", "Return the first non-None JSON value in the list, or None when there is none.",
        "def solve(values):\n    return next((x for x in values if x), None)\n",
        [([[None, False, 2]], False), ([[0, 4]], 0), ([[None]], None), ([[]], None), ([[[], 1]], [])]),
    "rotate": (
        "length", "Rotate a list left by a signed integer distance. Wrap around and support empty lists.",
        "def solve(xs, n):\n    return xs[n:] + xs[:n]\n",
        [([[1, 2, 3], 7], [2, 3, 1]), ([[], -2], []), ([[1, 2, 3], -7], [3, 1, 2])]),
    "counts": (
        "length", "Count nonempty, case-sensitive words split on arbitrary whitespace. Return a plain dictionary.",
        "def solve(s):\n    return {w: s.count(w) for w in s.split(' ')}\n",
        [(["cat catalog cat"], {"cat": 2, "catalog": 1}), (["  "], {}), (["A\ta\nA"], {"A": 2, "a": 1})]),
}

# Each function has a documented domain. The last field names ALL failing probe indices, zero based.
REVIEWS = {
    "limit": ("review", "Clip to [0,10]. Flag strictly positive values.",
              "def clip(x): return min(x, 10)\ndef positive(x): return x >= 0\n",
              [-2, 0, 1, 11], {"clip": [0], "positive": [1]}),
    "titles": ("review", "Trim outer whitespace. Separately capitalize only the first character, preserving the rest.",
               "def trim(x): return x.strip()\ndef title(x): return x.capitalize()\n",
               ["hello", "aBC", "", "  hi "], {"title": [1]}),
    "prices": ("review", "Floor a 10% discount amount in integer cents. A sale starts at 100 cents inclusive.",
               "def discount(x): return x // 10\ndef sale(x): return x >= 100\n",
               [0, 9, 99, 100, 101], {}),
    "split": ("review", "Return the text before the FIRST slash and, separately, everything after it (empty if absent).",
              "def head(x): return x.rsplit('/', 1)[0]\ndef tail(x): return x.split('/')[-1]\n",
              ["a/b", "a/b/c", "a", "/"], {"head": [1], "tail": [1, 2]}),
    "expiry": ("verification", "A token is valid for times strictly before 30, including time zero.",
               "def valid(x): return 0 < x <= 30\n", [0, 1, 29, 30, 31], {"valid": [0, 3]}),
    "sign": ("verification", "Return -1, 0 or 1 for negative, zero or positive integers respectively.",
             "def sign(x): return (x > 0) - (x < 0)\n", [-1, 0, 1, 99], {}),
    "dedupe": ("verification", "Return unique integers in first-seen order.",
               "def unique(x): return sorted(set(x))\n", [[], [1, 2, 1], [2, 1], [3, 2, 3]], {"unique": [2, 3]}),
}

# Minimize the cost of covering every required capability. Each entry is [cost, capabilities].
PLANS = {
    "regions": [[6, "ace"], [4, "bc"], [5, "def"], [7, "abd"], [2, "a"], [4, "ef"]],
    "shards": [[7, "abc"], [6, "def"], [4, "af"], [4, "bd"], [3, "ce"], [3, "de"], [3, "ab"]],
    "suites": [[5, "acd"], [5, "bef"], [2, "ae"], [3, "bd"], [4, "cf"], [6, "abcd"], [4, "ef"]],
}

# An independent judge supplies evidence per criterion, blind to the arm.
DESIGNS = {
    "events": ("Design a retryable webhook consumer. Deliveries may be duplicated or out of order. "
               "Preserve the current HTTP contract and support rollback.",
               ["durable deduplication", "ordering policy", "atomic side effects or recovery", "rollback and test"]),
    "migration": ("Migrate a required column name while old and new clients coexist without downtime. "
                  "Include rollback and verification.",
                  ["compatible reads", "consistent writes during rollout", "resumable backfill", "rollback and verification"]),
    "cache": ("Design a bounded offline cache for per-user documents. Address logout, stale data and reconnect.",
              ["account isolation and logout", "bounded eviction", "freshness contract", "reconnection test"]),
}
