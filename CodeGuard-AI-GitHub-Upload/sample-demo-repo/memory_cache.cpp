// Sample C++ cache helper with intentional memory safety issues for CodeGuard AI demo.

#include <cstring>
#include <iostream>

struct CacheEntry {
    char key[32];
    char value[64];
};

void store_entry(CacheEntry& entry, const char* user_key, const char* user_value) {
    // Intentional unbounded strcpy buffer overflow risk
    strcpy(entry.key, user_key);
    strcpy(entry.value, user_value);
}

int main() {
    CacheEntry entry{};
    store_entry(entry, "session_token", "demo_value");
    std::cout << "Stored key: " << entry.key << std::endl;
    return 0;
}
