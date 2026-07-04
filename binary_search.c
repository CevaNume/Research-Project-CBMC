#include <assert.h>
int binsearch(int x) {
	int a[8];
	// PRECONDITION
	__CPROVER_assume(a[0] <= a[1] && a[1] <= a[2] && a[2] <= a[3] && a[3] <= a[4]
		&& a[4] <= a[5] && a[5] <= a[6] && a[6] <= a[7]);
	signed low = 0, high = 7;
	int result = -1;
	while (result == -1 && low <= high) {
		signed middle = (high + low) / 2;
		if (a[middle] < x)
			high = middle - 1;
		else if (a[middle] > x)
			low = middle + 1;
		else // a[middle]=x !
			result = middle;
	}
	// POSTCONDITION
	assert((result != -1 && a[result] == x) || (result == -1 && (a[0] != x && a[1] != x && a[2] != x &&
		a[3] != x && a[4] != x && a[5] != x && a[6] != x && a[7] != x)));
	return result;
}
