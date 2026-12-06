#include "QuadTree.h"
#include <algorithm>

QuadTree::QuadTree(double minX, double maxX,
                   double minY, double maxY,
                   int depth)
    : minX(minX), maxX(maxX),
      minY(minY), maxY(maxY),
      depth(depth) {
}

bool QuadTree::Contains(double x, double y) const {

    return x >= minX && x <= maxX &&
           y >= minY && y <= maxY;
}

void QuadTree::Insert(double x, double y, double time) {

    if (!Contains(x, y))
        return;

    visitCount++;

    lastVisited = std::max(lastVisited, time);

    if (children[0]) {

        for (auto& child : children) {

            if (child->Contains(x, y)) {

                child->Insert(x, y, time);
                return;
            }
        }
    }

    if (depth == MAX_DEPTH)
        return;

    points.push_back({x, y, time});

    if (points.size() >= MAX_POINTS)
        Subdivide();
}

void QuadTree::Subdivide() {

    double midX = (minX + maxX) / 2;
    double midY = (minY + maxY) / 2;

    children[0] = std::make_unique<QuadTree>(
        minX, midX, minY, midY, depth + 1);

    children[1] = std::make_unique<QuadTree>(
        midX, maxX, minY, midY, depth + 1);

    children[2] = std::make_unique<QuadTree>(
        minX, midX, midY, maxY, depth + 1);

    children[3] = std::make_unique<QuadTree>(
        midX, maxX, midY, maxY, depth + 1);

    for (const auto& point : points) {

        for (auto& child : children) {

            if (child->Contains(point.x, point.y)) {

                child->Insert(
                    point.x, point.y, point.time);

                break;
            }
        }
    }

    points.clear();
}

double QuadTree::GetVisitDensity() const {

    double area = (maxX - minX) * (maxY - minY);

    return visitCount / area;
}

double QuadTree::GetCenterX() const {

    return (minX + maxX) / 2.0;
}

double QuadTree::GetCenterY() const {

    return (minY + maxY) / 2.0;

}

QuadTree* QuadTree::GetLeastVisitedRegion(double currentTime) {

    if (currentTime < reservedUntil)
        return nullptr;

    if (!children[0])
        return this;

    QuadTree* best = nullptr;

    for (auto& child : children) {

        QuadTree* candidate =
            child->GetLeastVisitedRegion(currentTime);

        if (candidate == nullptr)
            continue;

        if (best == nullptr ||
            candidate->GetVisitDensity() <
            best->GetVisitDensity()) {

            best = candidate;
        }
    }

    return best;
}

void QuadTree::Reserve(double currentTime) {
    reservedUntil = currentTime + 60.0;
}
