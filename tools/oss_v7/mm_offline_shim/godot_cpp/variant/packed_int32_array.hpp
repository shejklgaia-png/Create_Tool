#pragma once
// Independent standalone compilation compatibility only; not Godot ABI.
#include <vector>
#include <cstddef>
namespace godot {
class PackedInt32Array {
    std::vector<int> values;
public:
    void push_back(int x){values.push_back(x);}
    int size()const{return static_cast<int>(values.size());}
    int operator[](int i)const{return values.at(static_cast<std::size_t>(i));}
};
}
