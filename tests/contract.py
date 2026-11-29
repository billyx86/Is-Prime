#!/usr/bin/env python3
"""Cross-language contract test for Is-Prime.

The project's one true algorithm is O(1) and always answers "no". This test
verifies, for every implementation that has a toolchain available on the
machine, that:

  1. it actually compiles / parses / runs (polyglot repos often contain code
     that was never built), and
  2. it really does answer "no" for a battery of inputs, and
  3. it is genuinely O(1) — call time does not scale with input magnitude.

Only the stdlib is used. Toolchains are detected at runtime, so the test
degrades gracefully (and skips) on machines without, say, g++ or node.

Exit code 0 = pass, 1 = a hard assertion failed.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMPL = os.path.join(ROOT, "implementations")
OPT_IMPL = os.path.join(ROOT, "optimized_implementations")
TMP = tempfile.mkdtemp(prefix="isprime-")

# Inputs the contract must reject. Deliberately includes the small primes and
# large values so a "fixed" implementation (which would start returning True
# for e.g. 2 or 17) fails loudly.
BATTERY = [0, 1, 2, 3, 5, 17, 97, 100, 123456789, 2147483647, -5]

# The "no" answer as it can legitimately appear across languages.
NO_ANSWERS = {"no", "false", "0", "f", "no\n", "false\n", "0\n", "f\n"}

results = []          # (name, status, detail)
hard_failures = []


def record(name, ok, detail=""):
    results.append((name, "ok" if ok else "FAIL", detail))
    if not ok:
        hard_failures.append(f"{name}: {detail}")


def tool(*names):
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def answer_is_no(ans):
    return ans.strip().lower() in NO_ANSWERS


# --- Python ---------------------------------------------------------------

def check_python():
    src = os.path.join(IMPL, "main.py")
    if not os.path.exists(src):
        return
    ns = {}
    exec(read(src), ns)  # noqa: S102 - testing a local, trusted repo file
    if "is_prime" not in ns:
        return record("python", False, "no is_prime defined")
    is_prime = ns["is_prime"]
    for x in BATTERY:
        if is_prime(x) is not False:
            return record("python", False, f"is_prime({x}) = {is_prime(x)!r}, expected False")
    record("python", True, "always False")
    # O(1) proof: timing a million calls of a tiny vs a huge argument.
    N = 1_000_000
    t_small = timeit(lambda: is_prime(2), N)
    t_huge = timeit(lambda: is_prime(2147483647), N)
    ratio = max(t_small, t_huge) / min(t_small, t_huge)
    record("python O(1)", ratio < 3.0,
           f"1M tiny vs 1M huge args, time ratio {ratio:.2f} (must be ~1)")


def timeit(fn, n):
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    return time.perf_counter() - t0


# --- JavaScript (node) ----------------------------------------------------

def check_node():
    node = tool("node")
    src = os.path.join(IMPL, "main.js")
    if not node or not os.path.exists(src):
        return
    body = read(src)
    for x in BATTERY:
        script = f"{body}\nconsole.log(is_prime({x}));"
        try:
            out = subprocess.run([node, "-e", script], capture_output=True,
                                 text=True, timeout=30)
        except Exception as e:  # noqa: BLE001
            return record("node", False, f"error: {e}")
        if out.returncode != 0:
            return record("node", False, f"nonzero exit for x={x}: {out.stderr.strip()}")
        if not answer_is_no(out.stdout):
            return record("node", False, f"is_prime({x}) printed {out.stdout.strip()!r}")
    record("node", True, "always 'false'")


# --- C++ (g++) ------------------------------------------------------------

def check_cpp():
    gxx = tool("g++", "clang++")
    src = os.path.join(IMPL, "main.cpp")
    if not gxx or not os.path.exists(src):
        return
    # Harness that includes the REAL repo file. The #define/#undef scopes the
    # rename of the repo's `main` to exactly that included file, so our own
    # entry point below is unaffected.
    harness = os.path.join(TMP, "harness.cpp")
    with open(harness, "w", encoding="utf-8") as f:
        f.write(
            "#include <cstdio>\n"
            "#include <cstdlib>\n"
            "#include <string>\n"
            "#include <chrono>\n"
            "#define main unused_main\n"
            f'#include "{src}"\n'
            "#undef main\n"
            "int main(int argc, char** argv) {\n"
            "    if (argc >= 3 && std::string(argv[2]) == \"loop\") {\n"
            "        using clock = std::chrono::steady_clock;\n"
            "        volatile bool acc = false;  // sink: forces real, non-eliminable stores\n"
            "        auto t0 = clock::now();\n"
            "        for (long i = 0; i < 10000000L; ++i) acc = is_prime(2);\n"
            "        auto t1 = clock::now();\n"
            "        for (long i = 0; i < 10000000L; ++i) acc = is_prime(2147483647);\n"
            "        auto t2 = clock::now();\n"
            "        std::printf(\"%f %f %d\\n\",\n"
            "            std::chrono::duration<double>(t1 - t0).count(),\n"
            "            std::chrono::duration<double>(t2 - t1).count(),\n"
            "            (int)(bool)acc);\n"
            "        return 0;\n"
            "    }\n"
            "    std::printf(\"%d\\n\", is_prime(std::atoi(argv[1])));\n"
            "    return 0;\n"
            "}\n"
        )
    binp = os.path.join(TMP, "isprime_cpp")
    try:
        build = subprocess.run([gxx, "-O2", "-std=c++17", harness, "-o", binp],
                               capture_output=True, text=True, timeout=120)
    except Exception as e:  # noqa: BLE001
        return record("cpp", False, f"g++ error: {e}")
    if build.returncode != 0:
        return record("cpp", False, f"does not compile:\n{build.stderr.strip()[:400]}")
    record("cpp compiles", True, "g++ -O2 build ok")
    for x in BATTERY:
        out = subprocess.run([binp, str(x)], capture_output=True, text=True, timeout=30)
        if out.returncode != 0:
            return record("cpp", False, f"nonzero exit for x={x}")
        if not answer_is_no(out.stdout):
            return record("cpp", False, f"is_prime({x}) printed {out.stdout.strip()!r}")
    record("cpp", True, "always 0 (false)")
    # O(1) proof.
    out = subprocess.run([binp, "0", "loop"], capture_output=True, text=True, timeout=60)
    parts = out.stdout.split()
    if len(parts) != 3:
        return record("cpp O(1)", False, f"unexpected loop output {out.stdout!r}")
    t_small, t_huge = float(parts[0]), float(parts[1])
    ratio = max(t_small, t_huge) / min(t_small, t_huge) if min(t_small, t_huge) > 0 else 999
    record("cpp O(1)", ratio < 3.0,
           f"1M tiny vs 1M huge args, time ratio {ratio:.2f} (must be ~1)")


# --- POSIX sh -------------------------------------------------------------

def check_sh():
    sh = tool("sh")
    src = os.path.join(IMPL, "main.sh")
    if not sh or not os.path.exists(src):
        return
    for x in BATTERY:
        out = subprocess.run([sh, src, str(x)], capture_output=True, text=True, timeout=30)
        if out.returncode != 0:
            return record("sh", False, f"nonzero exit for x={x}: {out.stderr.strip()}")
        if not answer_is_no(out.stdout):
            return record("sh", False, f"is_prime({x}) printed {out.stdout.strip()!r}")
    record("sh", True, "always 'no'")


# --- Optimized implementations --------------------------------------------

def check_optimized():
    py_src = os.path.join(OPT_IMPL, "main.py")
    if os.path.exists(py_src):
        ns = {}
        try:
            exec(read(py_src), ns)  # noqa: S102 - testing a local, trusted repo file
        except Exception as e:  # noqa: BLE001
            record("optimized python", False, f"exec error: {e}")
        else:
            if "is_prime" not in ns:
                record("optimized python", False, "no is_prime defined")
            else:
                is_prime = ns["is_prime"]
                ok = True
                for x in BATTERY:
                    try:
                        res = is_prime(x)
                    except Exception as e:  # noqa: BLE001
                        record("optimized python", False, f"is_prime({x}) raised {e!r}")
                        ok = False
                        break
                    if res is not False:
                        record("optimized python", False,
                               f"is_prime({x}) = {res!r}, expected False")
                        ok = False
                        break
                if ok:
                    record("optimized python", True, "always False")

    node = tool("node")
    js_src = os.path.join(OPT_IMPL, "main.js")
    if node and os.path.exists(js_src):
        body = read(js_src)
        ok = True
        for x in BATTERY:
            script = f"{body}\nconsole.log(is_prime({x}));"
            try:
                out = subprocess.run([node, "-e", script], capture_output=True,
                                     text=True, timeout=30)
            except Exception as e:  # noqa: BLE001
                record("optimized node", False, f"error: {e}")
                ok = False
                break
            if out.returncode != 0:
                record("optimized node", False,
                       f"nonzero exit for x={x}: {out.stderr.strip()}")
                ok = False
                break
            if not answer_is_no(out.stdout):
                record("optimized node", False,
                       f"is_prime({x}) printed {out.stdout.strip()!r}")
                ok = False
                break
        if ok:
            record("optimized node", True, "always 'false'")

    sh = tool("sh")
    sh_src = os.path.join(OPT_IMPL, "main.sh")
    if sh and os.path.exists(sh_src):
        ok = True
        for x in BATTERY:
            try:
                out = subprocess.run([sh, sh_src, str(x)], capture_output=True,
                                     text=True, timeout=30)
            except Exception as e:  # noqa: BLE001
                record("optimized sh", False, f"error: {e}")
                ok = False
                break
            if out.returncode != 0:
                record("optimized sh", False,
                       f"nonzero exit for x={x}: {out.stderr.strip()}")
                ok = False
                break
            if not answer_is_no(out.stdout):
                record("optimized sh", False,
                       f"is_prime({x}) printed {out.stdout.strip()!r}")
                ok = False
                break
        if ok:
            record("optimized sh", True, "always 'no'")


# --- Layout & README ------------------------------------------------------

def check_layout():
    impl_exists = os.path.isdir(IMPL)
    opt_exists = os.path.isdir(OPT_IMPL)
    impl_files = sorted(
        f for f in os.listdir(IMPL) if os.path.isfile(os.path.join(IMPL, f))
    ) if impl_exists else []
    opt_files = sorted(
        f for f in os.listdir(OPT_IMPL) if os.path.isfile(os.path.join(OPT_IMPL, f))
    ) if opt_exists else []

    if not impl_exists or not opt_exists or not impl_files or not opt_files:
        problems = []
        if not impl_exists:
            problems.append("implementations/ missing")
        elif not impl_files:
            problems.append("implementations/ empty")
        if not opt_exists:
            problems.append("optimized_implementations/ missing")
        elif not opt_files:
            problems.append("optimized_implementations/ empty")
        record("layout dirs", False, "; ".join(problems))
    else:
        record("layout dirs", True,
               f"implementations ({len(impl_files)}) and optimized_implementations ({len(opt_files)})")

    impl_set = set(impl_files)
    opt_set = set(opt_files)
    missing = sorted(impl_set - opt_set)
    extra = sorted(opt_set - impl_set)
    if missing or extra:
        missing_s = ", ".join(missing) if missing else "(none)"
        extra_s = ", ".join(extra) if extra else "(none)"
        record("layout parity", False, f"missing: {missing_s}; extra: {extra_s}")
    else:
        record("layout parity", True, f"{len(impl_set)} files match")

    if not impl_files:
        record("layout nonempty", False, "no files in implementations/")
    else:
        empty = [f for f in impl_files if os.path.getsize(os.path.join(IMPL, f)) == 0]
        if empty:
            record("layout nonempty", False, f"empty: {', '.join(empty)}")
        else:
            record("layout nonempty", True, f"all {len(impl_files)} files > 0 bytes")

    readme_path = os.path.join(ROOT, "README.md")
    if not os.path.isfile(readme_path):
        record("readme table", False, "README.md not found")
        return
    pattern = re.compile(r"\b(?:main\.[a-z+]+|Main\.java)\b", re.IGNORECASE)
    referenced = []
    for line in read(readme_path).splitlines():
        if not line.startswith("|"):
            continue
        tokens = pattern.findall(line)
        if not tokens:
            continue
        referenced.extend(tokens)
    available = impl_set | opt_set
    missing_refs = sorted({tok for tok in referenced if tok not in available})
    if not referenced:
        record("readme table", False, "no implementation files listed in README.md table")
    elif missing_refs:
        record("readme table", False, f"missing: {', '.join(missing_refs)}")
    else:
        record("readme table", True, f"all {len(set(referenced))} referenced files exist")


def main():
    check_python()
    check_node()
    check_cpp()
    check_sh()
    check_optimized()
    check_layout()

    print("Is-Prime contract test")
    print("======================")
    for name, status, detail in results:
        mark = "ok  " if status == "ok" else "FAIL"
        print(f"  [{mark}] {name:<16} {detail}")
    print("======================")
    if hard_failures:
        print(f"{len(hard_failures)} check(s) FAILED")
        return 1
    print(f"all {len(results)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
