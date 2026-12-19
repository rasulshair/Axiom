#include <iostream>
int main() {
  // Dot [first, first+1, first+2, first+3] with [1,0,-1,2].
  for (int first : {1, 5, 9})
    std::cout << first - (first + 2) + 2 * (first + 3) << '\n';
}
