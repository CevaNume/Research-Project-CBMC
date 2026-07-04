#include <assert.h>
void bubble_sort(int arr[], int n) {
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n - i - 1; j++) {
            if (arr[j] > arr[j + 1]) {
                int tmp = arr[j];
                arr[j] = arr[j + 1];
                arr[j + 1] = tmp;
            }
        }
    }
}

void harness() {
    int size = 10;
    int a[10];
    for (int i = 0; i < size; i++) {
        a[i] = nondet_int(); // Forces the array to be entirely symbolic
    }

    bubble_sort(a, size);

    // Explicit assertion forces CBMC to evaluate the loop's output
    for (int i = 0; i < size - 1; i++) {
        __CPROVER_assert(a[i] <= a[i + 1], "Array is not sorted");
    }
}

int main() {
    harness();
}