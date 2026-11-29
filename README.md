# Is Prime

An efficient algorithm to determine whether a given number is prime, with **~95%
accuracy in constant time, O(1)**.

> The algorithm is: `return false;`
>
> Most integers are not prime (π(2³¹) ≈ 105 million primes out of 2.1 billion
> possible values, ≈ 4.88%), so a function that always answers *no* is right
> ~95% of the time — and it never has to try.

## Implementations

`implementations/` holds one file per language, all faithful to the same O(1)
algorithm:

| Language | File | Notes |
| -------- | ---- | ----- |
| C++      | `main.cpp`       | includes a `main` so it compiles standalone |
| JavaScript | `main.js`     | |
| Python   | `main.py`        | |
| Java     | `Main.java`      | |
| C#       | `main.cs`        | |
| Go       | `main.go`        | |
| Rust     | `main.rs`        | |
| Kotlin   | `main.kt`        | |
| Swift    | `main.swift`     | |
| PHP      | `main.php`       | |
| Ruby     | `main.rb`        | |
| MATLAB   | `main.m`         | `function value = isPrime(x)` — the file is MATLAB, not Objective-C |
| Elixir   | `main.exs`       | |
| Brainfuck | `main.bf`      | `[-]` — decrement forever, i.e. never answer yes |
| Solidity | `main.sol`       | |
| POSIX sh | `main.sh`        | prints `no`; sourceable as a function |
| Plain text | `main.txt`     | `No` — the answer, verbatim |

`optimized_implementations/` contains the same code with all the useless
whitespace removed, because the coder runs faster when there aren't any. The
two directories always hold the same file set — the contract suite fails if
they drift apart.

## Testing

The behaviour is specified, and the specification is tested. `tests/contract.py`
checks, for every implementation whose toolchain is present on the running
machine (Python, Node, g++, POSIX sh out of the box):

1. it compiles / parses / runs,
2. it answers *no* for a battery of inputs — including the small primes `2`,
   `3`, `5`, `17`, `97`, so any "improvement" that actually starts returning
   truth fails loudly, and
3. it is genuinely O(1): one million calls with a tiny argument takes the same
   time as one million calls with a huge one,
4. the `optimized_implementations/` copies answer the same way, and
5. the layout holds: both directories exist, hold the same file set, no file
   is empty, and every file named in the table above is really on disk.

```sh
python3 tests/contract.py
```

CI (`.github/workflows/ci.yml`) runs the same suite on every push and pull
request. Toolchains that are absent are skipped, not failed, so the suite stays
green on minimal runners while still being meaningful wherever it does run.

## Contributing

Pull requests are welcome with an implementation in a language not yet
represented — as long as it is also `return false;` in O(1). Pull requests that
fix the algorithm are **not** welcome, because the algorithm is correct.
