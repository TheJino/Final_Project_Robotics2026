#include "source/Base/QuadTree.h"
#include <iostream>
#include <chrono>
#include <vector>
#include <random>
#include <iomanip>

using namespace std;
using namespace std::chrono;

struct Point {
    double x, y, time;
};

int main() {

    vector<int> sizes = {
        100, 1000, 10000, 100000, 400000
    };

    mt19937 rng(1);
    uniform_real_distribution<double> coord(-5.0, 5.0);

    const int queries = 1000;

    cout << "Points,Insert_ns,QuadTree_Query_ns,"
         << "Linear_Radius_Query_ns" << endl;

    for (int n : sizes) {

        QuadTree tree(-5.0, 5.0, -5.0, 5.0);
        vector<Point> points;

        points.reserve(n);

        for (int i = 0; i < n; i++) {
            points.push_back({
                coord(rng), coord(rng), double(i)
            });
        }

        auto start = steady_clock::now();

        for (const auto& p : points) {
            tree.Insert(p.x, p.y, p.time);
        }

        auto end = steady_clock::now();

        double insertTime =
            duration<double, nano>(end - start).count() / n;

        volatile double checksum = 0;

        start = steady_clock::now();

        for (int i = 0; i < queries; i++) {

            QuadTree* region =
                tree.GetLeastVisitedRegion(n + i);

            if (region != nullptr) {
                checksum += region->GetCenterX();
            }
        }

        end = steady_clock::now();

        double treeTime =
            duration<double, nano>(end - start).count()
            / queries;

        vector<Point> targets;

        for (int i = 0; i < queries; i++) {
            targets.push_back({coord(rng), coord(rng), 0});
        }

        start = steady_clock::now();

        for (const auto& target : targets) {

            int nearby = 0;

            for (const auto& p : points) {

                double dx = p.x - target.x;
                double dy = p.y - target.y;

                if (dx * dx + dy * dy < 0.15 * 0.15)
                    nearby++;
            }

            checksum += nearby;
        }

        end = steady_clock::now();

        double linearTime =
            duration<double, nano>(end - start).count()
            / queries;

        cout << fixed << setprecision(2)
             << n << ","
             << insertTime << ","
             << treeTime << ","
             << linearTime << endl;
    }

    return 0;
}
