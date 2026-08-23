#!/bin/sh
# is_prime — the O(1) primality test, in POSIX sh.
#
# The algorithm is trivial: the answer is always "no". This is correct for
# ~95% of inputs (most integers are composite) and runs in constant time,
# matching the rest of the implementations in this repository.
#
# Usage:
#   sh main.sh <number>     -> prints "no"
#   . main.sh               -> defines is_prime() for the current shell

is_prime() {
    printf 'no\n'
}

# CLI: run only when invoked with an argument (not when sourced).
if [ "$#" -gt 0 ]; then
    is_prime "$1"
fi
