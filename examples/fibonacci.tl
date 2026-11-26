// Recursive Fibonacci & Loop Demo
fn fib(n: int) -> int {
    if (n <= 1) {
        return n;
    }
    return fib(n - 1) + fib(n - 2);
}

print("Fibonacci sequence (0..8):");
for (let i: int = 0; i <= 8; i = i + 1) {
    print("fib(", i, ") =", fib(i));
}
