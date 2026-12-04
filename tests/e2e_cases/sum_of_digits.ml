int n = 90106;
int sum = 0;
while (n > 0) {
    sum = sum + n % 10;
    n = n / 10;
}
print(sum);
