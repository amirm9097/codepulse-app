"""Structured learning paths.

Content is factual and based on standard competitive programming practice.
Practice links point to live Codeforces problem filters, never to invented
problem IDs. Topics are ordered by their real prerequisites.
"""
from urllib.parse import urlencode


def _cf(tag, low=None, high=None):
    params = {"order": "BY_RATING_ASC", "tags": tag.replace(" ", "+")}
    if low:
        params["min"] = low
    if high:
        params["max"] = high
    return f"https://codeforces.com/problemset?{urlencode(params, safe='+')}"


def _t(slug, title, summary, objectives, *, content="", code="", complexity="",
       tag="", prereq=None, low=800, high=1600):
    return {
        "slug": slug,
        "title": title,
        "summary": summary,
        "objectives": objectives,
        "content": content or summary,
        "code_example": code,
        "complexity": complexity,
        "practice_tag": tag,
        "practice_links": [_cf(tag, low, high), _cf(tag)] if tag else [],
        "prereq": prereq or [],
    }


PATHS = [
    {
        "slug": "fundamentals",
        "title": "Programming Fundamentals",
        "level": "beginner",
        "hours": 6,
        "description": "The base every other path needs: variables, loops, functions, arrays, strings, and integer limits.",
        "topics": [
            _t("fundamentals-io", "Input, Output, and Time Limits", "Read input fast, print exact output, and respect the time and memory limits.", ["Parse multiple test cases", "Estimate operations per second", "Avoid unnecessary output"], content="Most contests give 1 to 2 seconds per test file and roughly 10^8 simple operations per second. Use buffered input. Print the exact format the statement asks for.", code="import sys\n\ndata = sys.stdin.buffer.read().split()\nit = iter(data)\nt = int(next(it))\nfor _ in range(t):\n    n = int(next(it))\n    print(n)", complexity="I/O costs O(input size).", tag="implementation", low=800, high=1000),
            _t("fundamentals-loops", "Loops, Conditions, and Complexity", "Turn a statement into a loop and count how many times it runs.", ["Write nested loops", "Count operations", "Choose between O(n) and O(n^2)"], content="Before coding, count the operations. A loop inside a loop over n is O(n^2); with n = 10^5 that is too slow. Prefer one pass when possible.", complexity="A single pass over n items is O(n).", tag="implementation", low=800, high=1000, prereq=["fundamentals-io"]),
            _t("fundamentals-arrays", "Arrays and Strings", "Store sequences, index them correctly, and handle off-by-one errors.", ["Use 0-based indexing", "Compare strings", "Reverse and slice safely"], content="An array gives O(1) access by index. A string is a sequence of characters. Watch the last index: a valid index is 0 to length - 1.", code="s = 'codepulse'\nprint(s[0], s[-1], s[::-1])\nprint(len(s))", complexity="Index access O(1); slicing O(k).", tag="implementation", low=800, high=1000, prereq=["fundamentals-loops"]),
            _t("fundamentals-numbers", "Integers, Overflow, and Floating Point", "Use 64-bit integers, avoid overflow, and never compare floats directly.", ["Pick int or long long", "Understand modulo arithmetic", "Compare floats with epsilon"], content="In C++ an int holds about 2.1 * 10^9. Products of two large ints overflow, so use long long. Compare floats with a small epsilon, not with equality.", complexity="Fixed-size arithmetic is O(1).", tag="implementation", low=800, high=1100, prereq=["fundamentals-loops"]),
            _t("fundamentals-functions", "Functions and Recursion Basics", "Split code into functions and understand a recursive call and its base case.", ["Write a base case", "Trace recursion depth", "Return values correctly"], content="Every recursive function needs a base case and a step that moves toward it. Recursion depth equals the number of stacked calls.", complexity="Each call costs O(1) plus its children.", tag="implementation", low=800, high=1100, prereq=["fundamentals-numbers"]),
        ],
    },
    {
        "slug": "data-structures",
        "title": "Basic Data Structures",
        "level": "beginner",
        "hours": 8,
        "description": "Stacks, queues, sets, maps, and heaps with the operations each one makes cheap.",
        "topics": [
            _t("ds-stack-queue", "Stacks and Queues", "Last-in-first-out and first-in-first-out containers.", ["Push and pop a stack", "Enqueue and dequeue a queue", "Use a deque for both ends"], content="A stack removes the newest item (parentheses, undo). A queue removes the oldest item (BFS, scheduling). Both support push and pop in O(1).", code="from collections import deque\n\nstack = []\nstack.append(1); stack.pop()\nqueue = deque([1, 2])\nqueue.append(3); queue.popleft()", complexity="O(1) per operation.", tag="data structures", low=800, high=1200, prereq=["fundamentals-arrays"]),
            _t("ds-sets-maps", "Sets and Maps", "Hash sets and maps for fast membership and counts.", ["Count frequencies", "Test membership", "Iterate a sorted map"], content="A hash set answers membership in average O(1). A hash map stores a value per key. A sorted map keeps order and supports range queries at O(log n).", code="from collections import Counter\n\ncounts = Counter([1, 2, 2, 3])\nprint(counts[2])  # 2", complexity="Hash operations O(1) average; sorted map O(log n).", tag="data structures", low=800, high=1200, prereq=["ds-stack-queue"]),
            _t("ds-heap", "Priority Queues and Heaps", "Always get the smallest or largest item quickly.", ["Push and pop a heap", "Use a min-heap for k smallest", "Use negative keys for a max-heap"], content="A binary heap gives O(log n) push and pop and O(1) peek. Python's heapq is a min-heap; push -x to simulate a max-heap.", code="import heapq\n\nh = []\nheapq.heappush(h, 5)\nheapq.heappush(h, 2)\nprint(heapq.heappop(h))  # 2", complexity="Push O(log n), pop O(log n), peek O(1).", tag="data structures", low=900, high=1400, prereq=["ds-sets-maps"]),
            _t("ds-dsu", "Disjoint Set Union", "Merge groups and test whether two items are connected.", ["Implement find with path compression", "Union by size", "Count connected components"], content="DSU stores one parent per item. find follows parents and compresses the path. union joins two roots. With both optimizations each operation is almost O(1).", code="parent = list(range(n))\n\ndef find(x):\n    while parent[x] != x:\n        parent[x] = parent[parent[x]]\n        x = parent[x]\n    return x\n\ndef union(a, b):\n    ra, rb = find(a), find(b)\n    if ra != rb:\n        parent[rb] = ra", complexity="O(alpha(n)) amortized per operation.", tag="dsu", low=1100, high=1600, prereq=["ds-sets-maps"]),
        ],
    },
    {
        "slug": "sorting-searching",
        "title": "Sorting and Searching",
        "level": "beginner",
        "hours": 6,
        "description": "Sort by the right key and search over the sorted result.",
        "topics": [
            _t("sort-basics", "Sorting Basics", "Sort with a custom key and use sorting to simplify a problem.", ["Sort numbers and pairs", "Write a custom comparator", "Reason about O(n log n)"], content="Sorting costs O(n log n) and makes equal or adjacent items easy to compare. Many problems become simple after sorting.", code="items = [(3, 'c'), (1, 'a'), (2, 'b')]\nitems.sort(key=lambda x: x[0])\nprint(items)", complexity="O(n log n).", tag="sortings", low=800, high=1200, prereq=["fundamentals-arrays"]),
            _t("sort-two-sum", "Two Pointers on Sorted Data", "Use two moving indexes to find pairs and windows.", ["Move left and right pointers", "Avoid O(n^2) pair loops", "Handle duplicates"], content="On sorted data, a left pointer moves forward and a right pointer moves backward. Each step removes one impossible option, so the scan is O(n).", code="def has_pair(a, target):\n    i, j = 0, len(a) - 1\n    while i < j:\n        total = a[i] + a[j]\n        if total == target:\n            return True\n        if total < target:\n            i += 1\n        else:\n            j -= 1\n    return False", complexity="O(n) after O(n log n) sorting.", tag="two pointers", low=900, high=1500, prereq=["sort-basics"]),
            _t("search-linear-binary", "From Linear to Binary Search", "Understand when a sorted array allows halving the search space.", ["Implement binary search", "Avoid infinite loops", "Find the first true position"], content="Binary search needs a monotone rule: everything before a point is false, everything after is true. Halve the range each step. Use the lower-bound pattern to avoid off-by-one bugs.", code="def lower_bound(a, x):\n    lo, hi = 0, len(a)\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if a[mid] < x:\n            lo = mid + 1\n        else:\n            hi = mid\n    return lo", complexity="O(log n) per query.", tag="binary search", low=800, high=1400, prereq=["sort-basics"]),
        ],
    },
    {
        "slug": "binary-search",
        "title": "Binary Search",
        "level": "intermediate",
        "hours": 7,
        "description": "Move from searching an array to searching an answer.",
        "topics": [
            _t("bs-lower-upper", "Lower and Upper Bound", "Find the first element not less than x and the first element greater than x.", ["Use both bounds", "Count elements in a range", "Handle empty ranges"], content="lower_bound returns the first index with value >= x. upper_bound returns the first index with value > x. Their difference is the count of x.", complexity="O(log n) per query.", tag="binary search", low=1000, high=1500, prereq=["search-linear-binary"]),
            _t("bs-answer", "Binary Search on the Answer", "Search a numeric answer when a check is monotone.", ["Write a predicate", "Prove monotonicity", "Set the bounds correctly"], content="If 'can we do it with value v' is false below a threshold and true above it, binary search v. The predicate is the important part; it must be correct for every v.", code="def min_capacity(weights, days):\n    def ok(cap):\n        used, current = 1, 0\n        for w in weights:\n            if current + w > cap:\n                used += 1\n                current = 0\n            current += w\n        return used <= days\n    lo, hi = max(weights), sum(weights)\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if ok(mid):\n            hi = mid\n        else:\n            lo = mid + 1\n    return lo", complexity="O(n log range).", tag="binary search", low=1200, high=1700, prereq=["bs-lower-upper"]),
            _t("bs-prefix", "Binary Search with Prefix Sums", "Combine a prefix sum with a binary search for range conditions.", ["Build prefix sums", "Check a window in O(1)", "Search the first valid length"], content="A prefix sum answers a range sum in O(1). Combine it with binary search when the condition depends on a sum over a window.", complexity="O(n log n) or O(n) with two pointers.", tag="binary search", low=1300, high=1800, prereq=["bs-answer"]),
        ],
    },
    {
        "slug": "two-pointers",
        "title": "Two Pointers",
        "level": "intermediate",
        "hours": 5,
        "description": "Scan with two indexes to replace a nested loop.",
        "topics": [
            _t("tp-opposite", "Opposite Direction Pointers", "Move from both ends toward the middle.", ["Use sorted input", "Skip duplicates", "Prove each step is safe"], content="When the input is sorted, moving the left pointer right increases the pair sum; moving the right pointer left decreases it. This makes pair search linear.", complexity="O(n) after sorting.", tag="two pointers", low=1000, high=1600, prereq=["sort-two-sum"]),
            _t("tp-sliding-window", "Sliding Window", "Maintain a contiguous window and shrink it when a rule breaks.", ["Grow the right edge", "Shrink the left edge", "Track the best window"], content="A sliding window keeps a range and updates a running statistic. Each index enters and leaves at most once, so the total work is O(n).", code="def longest_unique(s):\n    seen = {}\n    best = left = 0\n    for right, ch in enumerate(s):\n        if ch in seen and seen[ch] >= left:\n            left = seen[ch] + 1\n        seen[ch] = right\n        best = max(best, right - left + 1)\n    return best", complexity="O(n).", tag="two pointers", low=1000, high=1600, prereq=["tp-opposite"]),
            _t("tp-fixed-window", "Fixed-Size Windows", "Compute a statistic for every window of size k.", ["Maintain a sum", "Update incrementally", "Handle window edges"], content="For a fixed window, add the entering item and remove the leaving item. Do not recompute the window from scratch.", complexity="O(n).", tag="two pointers", low=1000, high=1500, prereq=["tp-sliding-window"]),
        ],
    },
    {
        "slug": "prefix-sums",
        "title": "Prefix Sums",
        "level": "beginner",
        "hours": 4,
        "description": "Answer range sum questions in constant time.",
        "topics": [
            _t("ps-1d", "One-Dimensional Prefix Sums", "Precompute running sums for O(1) range queries.", ["Build the array", "Query [l, r]", "Handle an empty range"], content="prefix[i] is the sum of the first i items. The sum of [l, r] is prefix[r + 1] - prefix[l].", code="prefix = [0]\nfor value in a:\n    prefix.append(prefix[-1] + value)\n\ndef range_sum(l, r):\n    return prefix[r + 1] - prefix[l]", complexity="Build O(n), query O(1).", tag="data structures", low=800, high=1300, prereq=["fundamentals-arrays"]),
            _t("ps-2d", "Two-Dimensional Prefix Sums", "Answer rectangle sums in constant time.", ["Build a 2D prefix table", "Apply inclusion-exclusion", "Index rows and columns safely"], content="A 2D prefix table sums a rectangle with four lookups: add the big rectangle, subtract the two strips, add back the overlap.", complexity="Build O(n*m), query O(1).", tag="data structures", low=1100, high=1600, prereq=["ps-1d"]),
            _t("ps-difference", "Difference Arrays", "Apply many range updates and read the result once.", ["Mark a range update in O(1)", "Rebuild with a prefix sum", "Handle inclusive bounds"], content="Add +v at the start of a range and -v after its end. A final prefix sum applies every update at once.", complexity="O(1) per update, O(n) final rebuild.", tag="data structures", low=1100, high=1600, prereq=["ps-1d"]),
        ],
    },
    {
        "slug": "greedy",
        "title": "Greedy Algorithms",
        "level": "intermediate",
        "hours": 6,
        "description": "Make the locally best choice and prove it is safe.",
        "topics": [
            _t("greedy-exchange", "Exchange Arguments", "Prove that swapping two adjacent choices never makes the answer worse.", ["Compare two choices", "Order by a key", "Justify the greedy step"], content="An exchange argument shows that if an optimal solution differs from the greedy one, swapping the first difference does not hurt. That proves the greedy choice is safe.", complexity="Usually O(n log n) after sorting.", tag="greedy", low=1100, high=1600, prereq=["sort-basics"]),
            _t("greedy-intervals", "Interval Scheduling", "Choose the largest set of non-overlapping intervals.", ["Sort by end time", "Skip overlaps", "Count the chosen set"], content="Sort intervals by their end time and take each interval that starts after the last chosen end. This maximizes the number of intervals.", code="def max_intervals(intervals):\n    intervals.sort(key=lambda x: x[1])\n    count = 0\n    last_end = float('-inf')\n    for start, end in intervals:\n        if start >= last_end:\n            count += 1\n            last_end = end\n    return count", complexity="O(n log n).", tag="greedy", low=1100, high=1600, prereq=["greedy-exchange"]),
            _t("greedy-heap", "Greedy with a Heap", "Use a heap to keep the best available option.", ["Push candidates", "Pop the smallest or largest", "Maintain a feasible set"], content="When the greedy rule needs the cheapest or most expensive available item, a heap gives it in O(log n).", complexity="O(n log n).", tag="greedy", low=1200, high=1700, prereq=["ds-heap"]),
        ],
    },
    {
        "slug": "graphs",
        "title": "Graph Theory",
        "level": "intermediate",
        "hours": 10,
        "description": "Represent graphs, traverse them, and find shortest paths.",
        "topics": [
            _t("graphs-representation", "Graph Representation", "Store edges with adjacency lists and read them correctly.", ["Build an adjacency list", "Handle undirected edges", "Use 0-based or 1-based indexes consistently"], content="An adjacency list stores a list of neighbors per node. For an undirected edge add both directions. V is the number of nodes and E the number of edges.", complexity="Memory O(V + E).", tag="graphs", low=800, high=1300, prereq=["ds-stack-queue"]),
            _t("graphs-bfs", "Breadth-First Search", "Find the shortest path in an unweighted graph.", ["Use a queue", "Track visited nodes", "Record distances"], content="BFS visits nodes in order of distance from the source. The first time it reaches a node, the distance is minimal because every edge costs 1.", code="from collections import deque\n\ndef bfs(start, adj):\n    dist = {start: 0}\n    queue = deque([start])\n    while queue:\n        node = queue.popleft()\n        for neighbor in adj[node]:\n            if neighbor not in dist:\n                dist[neighbor] = dist[node] + 1\n                queue.append(neighbor)\n    return dist", complexity="O(V + E).", tag="graphs", low=1000, high=1500, prereq=["graphs-representation"]),
            _t("graphs-dfs", "Depth-First Search and Components", "Explore a graph recursively and count connected components.", ["Use a visited array", "Detect cycles", "Count components"], content="DFS goes as deep as possible before backtracking. Run it from every unvisited node to count components.", complexity="O(V + E).", tag="graphs", low=1000, high=1500, prereq=["graphs-representation"]),
            _t("graphs-dijkstra", "Dijkstra's Shortest Path", "Find shortest paths when edge weights are non-negative.", ["Use a priority queue", "Relax edges", "Reject stale heap entries"], content="Dijkstra repeatedly settles the closest unsettled node. It is correct only for non-negative weights. With a heap it runs in O((V + E) log V).", code="import heapq\n\ndef dijkstra(start, adj):\n    dist = {start: 0}\n    heap = [(0, start)]\n    while heap:\n        d, node = heapq.heappop(heap)\n        if d > dist.get(node, float('inf')):\n            continue\n        for neighbor, w in adj[node]:\n            nd = d + w\n            if nd < dist.get(neighbor, float('inf')):\n                dist[neighbor] = nd\n                heapq.heappush(heap, (nd, neighbor))\n    return dist", complexity="O((V + E) log V).", tag="shortest paths", low=1300, high=1800, prereq=["graphs-bfs", "ds-heap"]),
        ],
    },
    {
        "slug": "trees",
        "title": "Trees",
        "level": "intermediate",
        "hours": 7,
        "description": "Rooted trees, traversal orders, depth, and the lowest common ancestor idea.",
        "topics": [
            _t("trees-traversal", "Tree Traversal", "Visit parents before or after children.", ["Run DFS on a tree", "Compute depth", "Compute subtree size"], content="A tree has no cycles, so DFS from the root reaches every node once. Depth is the parent depth plus one. Subtree size is the sum of child sizes plus one.", complexity="O(V).", tag="trees", low=1100, high=1600, prereq=["graphs-dfs"]),
            _t("trees-diameter", "Tree Diameter", "Find the longest path between two nodes.", ["Run two BFS passes", "Track parent nodes", "Use edge weights correctly"], content="In an unweighted tree, BFS from any node finds a farthest node A; BFS from A finds the farthest node B, and A to B is a diameter. For weighted trees use Dijkstra instead.", complexity="O(V) unweighted, O((V + E) log V) weighted.", tag="trees", low=1300, high=1800, prereq=["trees-traversal"]),
            _t("trees-lca", "Lowest Common Ancestor", "Answer ancestor questions on a rooted tree.", ["Store parent pointers", "Lift by depth", "Use binary lifting"], content="First lift the deeper node to the same depth, then lift both together. Binary lifting precomputes 2^k ancestors so each query costs O(log n).", complexity="Precompute O(n log n), query O(log n).", tag="trees", low=1500, high=1900, prereq=["trees-traversal"]),
        ],
    },
    {
        "slug": "dp",
        "title": "Dynamic Programming",
        "level": "advanced",
        "hours": 12,
        "description": "Define states, transitions, and base cases for overlapping subproblems.",
        "topics": [
            _t("dp-intro", "States and Transitions", "Turn a problem into a table of overlapping subproblems.", ["Define the state", "Write the transition", "Set base cases and answer"], content="A DP state holds the minimum information needed to decide the next step. The transition uses smaller states. The base cases must be correct before any loop runs.", complexity="O(number of states * transition cost).", tag="dp", low=1100, high=1600, prereq=["fundamentals-functions"]),
            _t("dp-knapsack", "0/1 Knapsack", "Choose items under a capacity without reusing an item.", ["Write the 2D recurrence", "Compress to one dimension", "Loop capacity backwards"], content="dp[w] is the best value with capacity w. Iterate items, then capacity from high to low so each item is used at most once.", code="def knapsack(weights, values, capacity):\n    dp = [0] * (capacity + 1)\n    for w, v in zip(weights, values):\n        for c in range(capacity, w - 1, -1):\n            dp[c] = max(dp[c], dp[c - w] + v)\n    return dp[capacity]", complexity="O(n * capacity).", tag="dp", low=1200, high=1700, prereq=["dp-intro"]),
            _t("dp-grid", "Grid DP", "Count paths or compute minimum cost on a grid.", ["Define cell states", "Handle first row and column", "Use in-place updates"], content="dp[i][j] usually depends on the cell above and the cell to the left. Initialize the first row and column, then fill row by row.", complexity="O(rows * columns).", tag="dp", low=1000, high=1500, prereq=["dp-intro"]),
            _t("dp-lis", "Longest Increasing Subsequence", "Find the length of the longest strictly increasing subsequence.", ["Write the O(n^2) DP", "Use binary search for O(n log n)", "Keep the tails array"], content="The tails array stores the smallest possible tail of an increasing subsequence of each length. Binary search replaces the first tail that is at least the new value.", code="import bisect\n\ndef lis(a):\n    tails = []\n    for x in a:\n        i = bisect.bisect_left(tails, x)\n        if i == len(tails):\n            tails.append(x)\n        else:\n            tails[i] = x\n    return len(tails)", complexity="O(n log n).", tag="dp", low=1400, high=1800, prereq=["dp-intro", "bs-lower-upper"]),
        ],
    },
    {
        "slug": "number-theory",
        "title": "Number Theory",
        "level": "intermediate",
        "hours": 7,
        "description": "Primes, divisibility, gcd, modular arithmetic, and fast powers.",
        "topics": [
            _t("nt-primes", "Primes and Sieve", "Find every prime up to n efficiently.", ["Implement the sieve of Eratosthenes", "Understand the marking bound", "Count primes"], content="The sieve marks multiples of each prime starting at p*p. Every composite up to n is marked once by its smallest prime factor.", code="def sieve(n):\n    is_prime = [True] * (n + 1)\n    is_prime[0] = is_prime[1] = False\n    for p in range(2, int(n ** 0.5) + 1):\n        if is_prime[p]:\n            for multiple in range(p * p, n + 1, p):\n                is_prime[multiple] = False\n    return [i for i, ok in enumerate(is_prime) if ok]", complexity="O(n log log n).", tag="number theory", low=1000, high=1500, prereq=["fundamentals-numbers"]),
            _t("nt-gcd", "GCD, LCM, and the Euclidean Algorithm", "Compute the greatest common divisor quickly.", ["Use the Euclidean algorithm", "Compute LCM without overflow", "Use gcd for fraction reduction"], content="gcd(a, b) = gcd(b, a mod b) until b is zero. LCM is a / gcd(a, b) * b, computed in that order to avoid overflow.", code="import math\n\ng = math.gcd(a, b)\nlcm = a // g * b", complexity="O(log min(a, b)).", tag="number theory", low=900, high=1400, prereq=["fundamentals-numbers"]),
            _t("nt-modular", "Modular Arithmetic and Fast Power", "Work modulo a large prime without overflow.", ["Use modular addition and multiplication", "Implement binary exponentiation", "Compute modular inverse for a prime"], content="Compute powers by squaring: a^n in O(log n). For a prime modulus, the inverse of a is a^(p-2) mod p by Fermat's theorem.", code="def power(a, n, mod):\n    result = 1\n    a %= mod\n    while n:\n        if n & 1:\n            result = result * a % mod\n        a = a * a % mod\n        n >>= 1\n    return result", complexity="O(log n).", tag="number theory", low=1200, high=1700, prereq=["nt-gcd"]),
        ],
    },
    {
        "slug": "combinatorics",
        "title": "Combinatorics",
        "level": "advanced",
        "hours": 6,
        "description": "Counting, permutations, combinations, and binomial coefficients.",
        "topics": [
            _t("comb-basics", "Counting Rules", "Use the product and sum rules without double counting.", ["Apply the product rule", "Apply the sum rule", "Count complementary cases"], content="The product rule multiplies independent choices. The sum rule adds disjoint cases. Counting the complement sometimes simplifies the problem.", complexity="Depends on the loops used.", tag="combinatorics", low=1100, high=1600, prereq=["fundamentals-loops"]),
            _t("comb-binomial", "Binomial Coefficients", "Compute C(n, k) exactly or modulo a prime.", ["Use Pascal's triangle", "Use factorials and inverse factorials", "Handle large n"], content="C(n, k) = n! / (k! (n-k)!). Modulo a prime, precompute factorials and inverse factorials once, then answer each query in O(1).", code="MOD = 10**9 + 7\nfact = [1] * (n + 1)\nfor i in range(1, n + 1):\n    fact[i] = fact[i - 1] * i % MOD\ninv_fact = [1] * (n + 1)\ninv_fact[n] = pow(fact[n], MOD - 2, MOD)\nfor i in range(n, 0, -1):\n    inv_fact[i - 1] = inv_fact[i] * i % MOD\n\ndef choose(k):\n    return fact[n] * inv_fact[k] % MOD * inv_fact[n - k] % MOD", complexity="Precompute O(n), query O(1).", tag="combinatorics", low=1300, high=1800, prereq=["nt-modular"]),
            _t("comb-permutations", "Permutations and Inclusion-Exclusion", "Count arrangements and remove unwanted overlaps.", ["Count permutations", "Apply inclusion-exclusion", "Handle repeated items"], content="The number of permutations of n distinct items is n!. With repeats, divide by the factorial of each repeat count. Inclusion-exclusion adds and subtracts overlapping sets.", complexity="O(number of subsets) unless simplified.", tag="combinatorics", low=1400, high=1900, prereq=["comb-basics"]),
        ],
    },
    {
        "slug": "advanced-ds",
        "title": "Advanced Data Structures",
        "level": "advanced",
        "hours": 10,
        "description": "Segment trees, Fenwick trees, and sparse tables for range queries.",
        "topics": [
            _t("ads-fenwick", "Fenwick Tree", "Point updates and prefix queries in logarithmic time.", ["Update one index", "Query a prefix", "Use it for range sums"], content="A Fenwick tree stores partial sums. Moving to the next index adds the lowest set bit; moving to the parent removes it. It is shorter than a segment tree but supports fewer operations.", code="class Fenwick:\n    def __init__(self, n):\n        self.n = n\n        self.t = [0] * (n + 1)\n    def add(self, i, v):\n        while i <= self.n:\n            self.t[i] += v\n            i += i & -i\n    def sum(self, i):\n        total = 0\n        while i > 0:\n            total += self.t[i]\n            i -= i & -i\n        return total", complexity="O(log n) per operation.", tag="data structures", low=1400, high=1900, prereq=["ps-1d"]),
            _t("ads-segment", "Segment Tree", "Answer arbitrary range queries with lazy updates.", ["Build the tree", "Query a range", "Apply lazy propagation"], content="A segment tree stores a value per interval. A range query combines O(log n) intervals. Lazy propagation postpones updates to children until they are needed.", complexity="Build O(n), query and update O(log n).", tag="data structures", low=1500, high=2000, prereq=["ads-fenwick"]),
            _t("ads-sparse", "Sparse Table", "Answer static range minimum or maximum queries in O(1).", ["Precompute powers of two", "Combine overlapping blocks", "Know the static limitation"], content="A sparse table stores the answer for every interval of length 2^k. It cannot handle updates. For a range, combine two overlapping blocks of the largest power of two that fits.", complexity="Precompute O(n log n), query O(1).", tag="data structures", low=1500, high=2000, prereq=["ads-segment"]),
        ],
    },
    {
        "slug": "cp-techniques",
        "title": "Competitive Programming Techniques",
        "level": "advanced",
        "hours": 8,
        "description": "Meet-in-the-middle, bitmasks, coordinate compression, and contest strategy.",
        "topics": [
            _t("cp-bitmask", "Bitmasks", "Represent small sets as integers and iterate their subsets.", ["Test and set a bit", "Enumerate subsets", "Use bitmask DP"], content="A bitmask stores up to 64 boolean values in an integer. Integer bit operations are fast. Enumerating all subsets of a k-bit mask costs 2^k.", code="mask = 0b1011\nprint(mask & (1 << 2))  # is bit 2 set?\nmask |= 1 << 1           # set bit 1\nmask &= ~(1 << 0)        # clear bit 0", complexity="O(1) per bit operation; O(2^k) per full subset enumeration.", tag="bitmasks", low=1200, high=1700, prereq=["fundamentals-numbers"]),
            _t("cp-meet-middle", "Meet in the Middle", "Split an exponential search into two halves and combine them.", ["Split the input", "Enumerate both halves", "Combine with binary search"], content="When n is around 40, 2^n is too large but 2^(n/2) is fine. Enumerate each half, then match results with sorting and binary search.", complexity="O(2^(n/2) * n) typically.", tag="meet-in-the-middle", low=1600, high=2100, prereq=["bs-lower-upper"]),
            _t("cp-compression", "Coordinate Compression", "Map large values to small ranks while keeping order.", ["Sort unique values", "Binary search a rank", "Use ranks as indexes"], content="Coordinate compression replaces a large value range with ranks from 0 to k-1. It lets you index arrays and Fenwick trees with real values.", complexity="O(n log n).", tag="data structures", low=1300, high=1800, prereq=["bs-lower-upper"]),
            _t("cp-strategy", "Contest Strategy", "Read, choose, and debug under time pressure.", ["Read all problems first", "Pick by expected difficulty", "Write a brute force to test"], content="Read every problem early and start with the one you can implement fastest. Write a brute force for small inputs and compare it with your fast solution on random tests.", complexity="O(your decisions).", tag="implementation", low=800, high=1200, prereq=["fundamentals-io"]),
        ],
    },
]
