#include "src/modules/individual/variant_mine.hpp"
#include <iostream>
#include <iterator>
int main() {
    std::string body((std::istreambuf_iterator<char>(std::cin)), {});
    auto in = TaskVariant::parse(body);
    auto err = TaskVariant::validate(in);
    if (!err.empty()) {
        std::cout << "{\"error\":\"" << err << "\"}\n";
        return 2;
    }
    std::cout << TaskVariant::to_json(TaskVariant::calculate(in)) << '\n';
}
