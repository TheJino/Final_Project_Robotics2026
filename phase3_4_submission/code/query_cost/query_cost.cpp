// Phase 4 server-query-cost microbenchmark.
// Compares, for the query the teammate's algorithm actually uses
//   (find the least-visited unreserved region) and for inserting a visit point:
//   QT   : teammate's QuadTree (QuadTree.{h,cpp} compiled unmodified from the repo)
//   QTP  : HYPOTHETICAL pruned quadtree (same split rule, cached per-node min leaf density) - NOT the teammate's code
//   LIN  : linear scan over all logged visit points (bin into 32x32 cells, take least-visited)
//   GRID : fixed uniform 32x32 grid (counts per cell, scan cells for the minimum)
// Build:  see Makefile.  Compiled with -fno-access-control only in this TU so that the
// real tree's nodes can be counted without editing QuadTree.h.
#include "QuadTree.h"   // teammate's header (include path points at the original dir)
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <random>
#include <string>
#include <vector>

using Clock = std::chrono::steady_clock;
static constexpr double LO = -5.0, HI = 5.0;
static constexpr int GRID = 32;                // 32x32 = depth-5 resolution of the quadtree
static constexpr int CELLS = GRID * GRID;
static volatile double g_sink = 0;
#define BARRIER() asm volatile("" ::: "memory")

struct Pt { double x, y, t; };                 // same fields as the controller's VisitedPoint

// ---------------------------------------------------------------- point generators
static std::vector<Pt> gen_points(const std::string& dist, size_t n, uint64_t seed) {
    std::mt19937_64 rng(seed);
    std::uniform_real_distribution<double> U(LO, HI);
    std::vector<Pt> v; v.reserve(n);
    if (dist == "uniform") {
        for (size_t i = 0; i < n; i++) v.push_back({U(rng), U(rng), (double)i * 0.01});
    } else {                                   // clustered: 4 Gaussian blobs (sigma 0.7 m) + 10% uniform background
        std::normal_distribution<double> G(0.0, 0.7);
        double cx[4], cy[4];
        for (int k = 0; k < 4; k++) { cx[k] = U(rng) * 0.7; cy[k] = U(rng) * 0.7; }
        std::uniform_real_distribution<double> P(0, 1);
        std::uniform_int_distribution<int> C(0, 3);
        for (size_t i = 0; i < n; i++) {
            double x, y;
            if (P(rng) < 0.10) { x = U(rng); y = U(rng); }
            else { int k = C(rng); do { x = cx[k] + G(rng); y = cy[k] + G(rng); } while (x < LO || x > HI || y < LO || y > HI); }
            v.push_back({x, y, (double)i * 0.01});
        }
    }
    return v;
}

// ---------------------------------------------------------------- (a) instrumented mirror of the teammate's query
// Same logic as QuadTree::GetLeastVisitedRegion, but counts visited nodes. Used only to count and to
// cross-check that it returns the same node as the real method.
static QuadTree* mirror_query(QuadTree* n, double now, size_t& visited) {
    visited++;
    if (now < n->reservedUntil) return nullptr;
    if (!n->children[0]) return n;
    QuadTree* best = nullptr;
    for (auto& c : n->children) {
        QuadTree* cand = mirror_query(c.get(), now, visited);
        if (!cand) continue;
        if (!best || cand->GetVisitDensity() < best->GetVisitDensity()) best = cand;
    }
    return best;
}
static void tree_stats(const QuadTree* n, size_t& nodes, size_t& leaves, int& maxdepth) {
    nodes++;
    maxdepth = std::max(maxdepth, n->depth);
    if (!n->children[0]) { leaves++; return; }
    for (auto& c : n->children) tree_stats(c.get(), nodes, leaves, maxdepth);
}

// ---------------------------------------------------------------- (a') HYPOTHETICAL pruned quadtree
// Same split rule as the teammate's (8 points -> split, max depth 5, visits counted at max depth) plus a
// cached "min leaf density below me" so a query follows one root-to-leaf path. Ignores reservations and the
// distance-from-nest weighting. Exists only to show what an O(depth) query would cost.
struct PNode {
    double x0, x1, y0, y1; int depth; int count = 0; double minDen = 0;
    std::vector<Pt> pts; std::unique_ptr<PNode> ch[4];
    PNode(double a, double b, double c, double d, int dep) : x0(a), x1(b), y0(c), y1(d), depth(dep) {}
    bool contains(double x, double y) const { return x >= x0 && x <= x1 && y >= y0 && y <= y1; }
    double density() const { return count / ((x1 - x0) * (y1 - y0)); }
    void split() {
        double mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
        ch[0].reset(new PNode(x0, mx, y0, my, depth + 1)); ch[1].reset(new PNode(mx, x1, y0, my, depth + 1));
        ch[2].reset(new PNode(x0, mx, my, y1, depth + 1)); ch[3].reset(new PNode(mx, x1, my, y1, depth + 1));
        auto old = std::move(pts); pts.clear();
        for (auto& p : old) for (auto& c : ch) if (c->contains(p.x, p.y)) { c->insert(p); break; }
        refresh();
    }
    void refresh() { if (!ch[0]) { minDen = density(); return; } double m = 1e300; for (auto& c : ch) m = std::min(m, c->minDen); minDen = m; }
    void insert(const Pt& p) {
        if (!contains(p.x, p.y)) return;
        count++;
        if (ch[0]) { for (auto& c : ch) if (c->contains(p.x, p.y)) { c->insert(p); break; } refresh(); return; }
        if (depth == 5) { refresh(); return; }
        pts.push_back(p);
        if (pts.size() >= 8) split(); else refresh();
    }
    const PNode* query(size_t& visited) const {
        const PNode* n = this; visited++;
        while (n->ch[0]) { const PNode* b = nullptr; for (auto& c : n->ch) { visited++; if (!b || c->minDen < b->minDen) b = c.get(); } n = b; }
        return n;
    }
};

// ---------------------------------------------------------------- (b)/(c) grid + linear scan
static inline int cell_of(double x, double y) {
    int i = (int)((x - LO) / (HI - LO) * GRID), j = (int)((y - LO) / (HI - LO) * GRID);
    i = std::min(std::max(i, 0), GRID - 1); j = std::min(std::max(j, 0), GRID - 1);
    return j * GRID + i;
}
struct Grid {
    int cnt[CELLS]; bool reserved[CELLS];
    Grid() { std::memset(cnt, 0, sizeof cnt); std::memset(reserved, 0, sizeof reserved); }
    void insert(const Pt& p) { cnt[cell_of(p.x, p.y)]++; }
    __attribute__((noinline)) int query() const {
        int best = -1, bc = 0x7fffffff;
        for (int c = 0; c < CELLS; c++) if (!reserved[c] && cnt[c] < bc) { bc = cnt[c]; best = c; }
        return best;
    }
};
// Linear scan: raw points only; every query re-bins all N logged points, then picks the least-visited cell.
__attribute__((noinline)) static int linear_query(const std::vector<Pt>& pts, const bool* reserved) {
    int cnt[CELLS]; std::memset(cnt, 0, sizeof cnt);
    for (const Pt& p : pts) cnt[cell_of(p.x, p.y)]++;
    int best = -1, bc = 0x7fffffff;
    for (int c = 0; c < CELLS; c++) if (!reserved[c] && cnt[c] < bc) { bc = cnt[c]; best = c; }
    return best;
}

// ---------------------------------------------------------------- timing helpers
static double median(std::vector<double> v) { std::sort(v.begin(), v.end()); size_t n = v.size(); return n % 2 ? v[n / 2] : 0.5 * (v[n / 2 - 1] + v[n / 2]); }
template <class F> static double time_batch_ns(F&& f, size_t K) {
    auto t0 = Clock::now(); for (size_t i = 0; i < K; i++) { f(); BARRIER(); } auto t1 = Clock::now();
    return std::chrono::duration<double, std::nano>(t1 - t0).count() / (double)K;
}
// median over `reps` batches; K is calibrated so that a batch lasts >= ~3 ms
template <class F> static double time_query_ns(F&& f, int reps) {
    double est = time_batch_ns(f, 3); size_t K = (size_t)std::max(1.0, std::ceil(3e6 / std::max(est, 1.0)));
    time_batch_ns(f, K);                       // warm-up
    std::vector<double> s; for (int r = 0; r < reps; r++) s.push_back(time_batch_ns(f, K));
    return median(s);
}
template <class Make, class Ins> static double time_insert_ns(Make&& make, Ins&& ins, const std::vector<Pt>& pts, int reps) {
    std::vector<double> s;
    for (int r = 0; r < reps; r++) {
        auto st = make();
        auto t0 = Clock::now(); for (const Pt& p : pts) ins(*st, p); BARRIER(); auto t1 = Clock::now();
        s.push_back(std::chrono::duration<double, std::nano>(t1 - t0).count() / (double)pts.size());
    }
    return median(s);
}

int main(int argc, char** argv) {
    int run_id = argc > 1 ? std::atoi(argv[1]) : 1;
    int reps = argc > 2 ? std::atoi(argv[2]) : 21;
    std::vector<size_t> Ns = {100, 200, 600, 1000, 3600, 10000, 30000, 100000, 200000, 400000};
    std::vector<std::string> dists = {"uniform", "clustered"};
    std::printf("run,structure,distribution,N,query_ns,insert_ns,visited_per_query,visited_unit,tree_nodes,tree_leaves,tree_maxdepth\n");
    for (auto& dist : dists) for (size_t N : Ns) {
        auto pts = gen_points(dist, N, 1234 + N);            // same points in every run -> only timing noise differs
        int ireps = N >= 100000 ? std::max(5, reps / 3) : reps;
        // ---- (a) teammate's quadtree
        QuadTree tree(LO, HI, LO, HI);
        for (const Pt& p : pts) tree.Insert(p.x, p.y, p.t);
        const double now = 1e9;                                // everything unreserved (pure query cost)
        size_t visited = 0; QuadTree* mq = mirror_query(&tree, now, visited);
        QuadTree* rq = tree.GetLeastVisitedRegion(now);
        if (mq != rq) { std::fprintf(stderr, "MISMATCH mirror vs real query\n"); return 2; }
        size_t nodes = 0, leaves = 0; int md = 0; tree_stats(&tree, nodes, leaves, md);
        double q_qt = time_query_ns([&] { g_sink = (double)(uintptr_t)tree.GetLeastVisitedRegion(now); }, reps);
        double i_qt = time_insert_ns([] { return std::make_unique<QuadTree>(LO, HI, LO, HI); },
                                     [](QuadTree& t, const Pt& p) { t.Insert(p.x, p.y, p.t); }, pts, ireps);
        std::printf("%d,quadtree_teammate,%s,%zu,%.1f,%.2f,%zu,nodes,%zu,%zu,%d\n", run_id, dist.c_str(), N, q_qt, i_qt, visited, nodes, leaves, md);
        // ---- (a') hypothetical pruned quadtree
        PNode pt(LO, HI, LO, HI, 0);
        for (const Pt& p : pts) pt.insert(p);
        size_t pv = 0; const PNode* pq = pt.query(pv);
        if (std::fabs(pq->density() - rq->GetVisitDensity()) > 1e-12) { std::fprintf(stderr, "MISMATCH pruned vs real density %g %g\n", pq->density(), rq->GetVisitDensity()); return 4; }
        double q_p = time_query_ns([&] { size_t v = 0; g_sink = (double)(uintptr_t)pt.query(v); }, reps);
        double i_p = time_insert_ns([] { return std::make_unique<PNode>(LO, HI, LO, HI, 0); },
                                    [](PNode& t, const Pt& p) { t.insert(p); }, pts, ireps);
        std::printf("%d,quadtree_pruned_HYPOTHETICAL,%s,%zu,%.1f,%.2f,%zu,nodes,%zu,%zu,%d\n", run_id, dist.c_str(), N, q_p, i_p, pv, nodes, leaves, md);
        // ---- (c) fixed 32x32 grid
        Grid grid; for (const Pt& p : pts) grid.insert(p);
        double q_g = time_query_ns([&] { g_sink = grid.query(); }, reps);
        double i_g = time_insert_ns([] { return std::make_unique<Grid>(); }, [](Grid& g, const Pt& p) { g.insert(p); }, pts, ireps);
        std::printf("%d,grid_32x32,%s,%zu,%.1f,%.2f,%d,cells,0,0,0\n", run_id, dist.c_str(), N, q_g, i_g, CELLS);
        // ---- (b) linear scan over all logged points
        bool res[CELLS]; std::memset(res, 0, sizeof res);
        if (linear_query(pts, res) != grid.query()) { std::fprintf(stderr, "MISMATCH linear vs grid\n"); return 3; }
        double q_l = time_query_ns([&] { g_sink = linear_query(pts, res); }, reps);
        double i_l = time_insert_ns([] { return std::make_unique<std::vector<Pt>>(); },
                                    [](std::vector<Pt>& v, const Pt& p) { v.push_back(p); }, pts, ireps);
        std::printf("%d,linear_scan,%s,%zu,%.1f,%.2f,%zu,points(+1024 cells),0,0,0\n", run_id, dist.c_str(), N, q_l, i_l, N);
        std::fflush(stdout);
    }
    return 0;
}
