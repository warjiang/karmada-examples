// Teaching example, NOT copied from seekdb's implementation.
// Build: clang++ -std=c++17 -Wall -Wextra -Werror cpp/01_distance.cpp -o build/01_distance
#include <cmath>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <vector>

double l2_distance(const std::vector<float>& a, const std::vector<float>& b)
{
    if (a.size() != b.size()) {
        throw std::invalid_argument("vector dimensions must match");
    }

    double squared_sum = 0.0;
    for (std::size_t i = 0; i < a.size(); ++i) {
        const double delta = static_cast<double>(a[i]) - b[i];
        squared_sum += delta * delta;
    }
    return std::sqrt(squared_sum);
}

int main()
{
    const std::vector<float> query{1.0F, 0.0F, 0.0F};
    const std::vector<float> note{0.9F, 0.1F, 0.0F};
    const double actual = l2_distance(query, note);
    const double expected = std::sqrt(0.02);
    std::cout << std::fixed << std::setprecision(6)
              << "distance = " << actual << '\n';

    if (std::abs(actual - expected) > 1e-6) {
        std::cerr << "FAIL: distance is not the expected value\n";
        return 1;
    }
    if (l2_distance(query, query) != 0.0) {
        std::cerr << "FAIL: self distance is not zero\n";
        return 1;
    }
    try {
        l2_distance(query, std::vector<float>{1.0F, 0.0F});
        std::cerr << "FAIL: a dimension mismatch must be rejected\n";
        return 1;
    } catch (const std::invalid_argument&) {
        std::cout << "PASS: dimension mismatch rejected\n";
    }
    std::cout << "PASS: normal distance and self distance verified\n";
    return 0;
}
