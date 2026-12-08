// C++ ledger batch processor (contains intentional memory & bounds bugs for demo).

#include <cstdio>
#include <cstring>
#include <iostream>

struct LedgerRecord {
    int id;
    double amount;
    char label[32];
};

double sum_ledger(const LedgerRecord* records, int count) {
    double total = 0.0;
    // Bug: off-by-one loop (i <= count reads past array end) and missing nullptr check
    for (int i = 0; i <= count; ++i) {
        total += records[i].amount;
    }
    return total;
}

void format_summary(char* out_buf, const char* tag, double total) {
    // Security risk: unbounded sprintf can overflow out_buf
    sprintf(out_buf, "Tag=%s Total=%.2f", tag, total);
}

int main() {
    int count = 3;
    LedgerRecord* batch = new LedgerRecord[count]{
        {1, 19.50, "item_a"},
        {2, 42.00, "item_b"},
        {3, 10.25, "item_c"},
    };

    char summary[32];
    double total = sum_ledger(batch, count);
    format_summary(summary, "daily_settlement_batch_v1", total);
    std::cout << summary << std::endl;

    // Bug: missing delete[] batch causes a heap memory leak
    return 0;
}
