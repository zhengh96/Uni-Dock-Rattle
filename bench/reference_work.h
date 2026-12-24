// Isolated upstream CPU diagnostic only. No I/O or dynamic growth inside the chains.
#pragma once

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <sstream>
#include <type_traits>
#include <vector>
#include <omp.h>

namespace rw {
static_assert(USE_OPENMP && std::is_same_v<Real, float> && sizeof(float) == sizeof(unsigned));

inline unsigned bits(float value) {
    unsigned word;
    std::memcpy(&word, &value, sizeof(word));
    return word;
}

struct Local {
    int chain = -1, worker = -1, limit = 0;
    unsigned quick = 0, energy = 0, initial = 0, last = 0, returned = 0;
    int skipped = 0, accepted = 0, improved = 0;
    int evaluations = 0, steps = 0, attempts = 0, rejected = 0;
    int prior_gradient = 0, deadline = 0, rollback = 0;
    unsigned char* lines = nullptr;
};

struct Chain {
    int worker = -1, count = 0, mutations = 0, checks = 0, deadline = 0;
    Local proposals[20];
};

inline int seed, atoms, limit;
inline Chain chains[64];
inline Local refined[64];
inline Local* current = nullptr;
inline std::vector<unsigned char> lines;

inline void start(int threads, int molecules, int n, int count, int steps, int budget,
                  int initial_seed, bool random) {
    if (!lines.empty() || threads != 1 || molecules != 1 || !random || count != 64 ||
        steps != 20 || n <= 0 || budget != (25 + n) / 3) std::abort();
    seed = initial_seed;
    atoms = n;
    limit = budget;
    lines.resize(64 * (20 * std::size_t(limit) + 5));
    auto* cursor = lines.data();
    for (auto& chain : chains) {
        for (auto& item : chain.proposals) {
            item.limit = limit;
            item.lines = cursor;
            cursor += limit;
        }
    }
    for (auto& item : refined) {
        item.limit = 5;
        item.lines = cursor;
        cursor += 5;
    }
}

inline void local(std::ostream& out, const Local& r) {
    out << ' ' << r.evaluations << ' ' << r.steps << ' ' << r.attempts << ' ' << r.rejected
        << ' ' << r.prior_gradient << ' ' << r.deadline << ' ' << r.rollback
        << ' ' << r.initial << ' ' << r.last << ' ' << r.returned;
    for (int i = 0; i < r.steps; ++i) out << ' ' << int(r.lines[i]);
    out << '\n';
}

inline void finish(int count) {
    std::ostringstream out;
    out << "reference1 " << seed << ' ' << atoms << " 64 20 " << limit << " 5 " << count << '\n';
    for (int id = 0; id < 64; ++id) {
        const auto& c = chains[id];
        out << "chain " << id << ' ' << c.worker << ' ' << c.count << ' ' << c.mutations
            << ' ' << c.checks << ' ' << c.deadline << '\n';
        for (int i = 0; i < c.count; ++i) {
            const auto& p = c.proposals[i];
            out << "proposal " << id << ' ' << i << ' ' << p.quick << ' ' << p.skipped
                << ' ' << p.accepted << ' ' << p.improved << ' ' << p.energy;
            local(out, p);
        }
    }
    for (int i = 0; i < count; ++i) {
        const auto& r = refined[i];
        out << "refine " << r.chain << ' ' << i << ' ' << r.worker;
        local(out, r);
    }
    out << "end\n";
    const auto text = out.str();
    auto* file = std::fopen("reference.work", "wx");
    if (!file) std::abort();
    const auto size = std::fwrite(text.data(), 1, text.size(), file);
    if (std::fclose(file) != 0 || size != text.size()) std::abort();
}
} // namespace rw
