int row = 1;
while (row <= 3) {
    int column = 1;
    int total = 0;
    while (column <= row) {
        total = total + row * column;
        column = column + 1;
    }
    print(total);
    row = row + 1;
}
