// Constant Folding & Arithmetic Precedence Demo
let base: int = 10 + 20 * 3;
let ratio: float = 5.5;
let scaled: float = base * ratio;

fn square(x: int) -> int {
    return x * x;
}

print("Base (10 + 20 * 3):", base);
print("Scaled:", scaled);
print("Square of 9:", square(9));
