// Control Flow, Boolean Logic & While Loop Demo
let count: int = 1;
let active: bool = true;

while (count <= 5 and active) {
    if (count % 2 == 0) {
        print(count, "is even");
    } elif (count == 3) {
        print(count, "is special prime");
    } else {
        print(count, "is odd");
    }
    count = count + 1;
}
