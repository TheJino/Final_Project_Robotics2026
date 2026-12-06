#ifndef QUADTREE_H
#define QUADTREE_H

#include <vector>
#include <memory>

class QuadTree {

public:

    QuadTree(double minX, double maxX,
             double minY, double maxY,
             int depth = 0);

    void Insert(double x, double y, double time);

    bool Contains(double x, double y) const;
    int GetVisitCount() const {
	return visitCount;
}
    double GetVisitDensity() const;

QuadTree* GetLeastVisitedRegion(
    double currentTime,
    double robotX,
    double robotY
);

double GetSelectionCost(double robotX, double robotY) const;

void Reserve(double currentTime);

double GetCenterX() const;

double GetCenterY() const;


private:

    struct Point {
        double x;
        double y;
        double time;
    };

    double minX, maxX;
    double minY, maxY;

    int depth;
    int visitCount = 0;

    double lastVisited = 0;
    double reservedUntil = 0;

    std::vector<Point> points;

    std::unique_ptr<QuadTree> children[4];

    static constexpr int MAX_POINTS = 8;
    static constexpr int MAX_DEPTH = 5;

    void Subdivide();

};

#endif
